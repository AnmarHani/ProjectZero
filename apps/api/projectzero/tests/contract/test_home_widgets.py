# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from django.test import Client

from projectzero.core import branding, home_widgets
from projectzero.tests.give import give
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("branding", "integration")]

URL = "/api/workspaces/northwind/home-preferences/"
PLANES = {"quick_links", "recents", "my_stickies"}


@pytest.fixture
def project(workspace):
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


@pytest.fixture
def person(make_user, project):
    """`person("sara@example.com")` asks as this person, who works in a project."""

    def sign_in(email):
        user = make_user(email)
        give(user, "editor", {"project": project.id})
        client = Client()
        client.force_login(user)

        def ask(key=None, **changes):
            if key:
                response = client.patch(f"{URL}{key}/", json.dumps(changes), content_type="application/json")
            else:
                response = client.get(URL)
            assert response.status_code == 200, response.content
            return response.json()

        return ask

    return sign_in


@pytest.fixture
def shortcuts(workspace):
    link = {"title_en": "Wiki", "title_ar": "", "url": "https://wiki.example.com/"}
    branding.update(workspace.owner, {"home_shortcuts": [link]})


def by_key(rows):
    assert len({row["key"] for row in rows}) == len(rows)
    return {row["key"]: row for row in rows}


def test_our_widget_is_among_planes_and_comes_first(person, shortcuts):
    sara = person("sara@example.com")
    first = by_key(sara())
    assert first.keys() == PLANES | {"pz_shortcuts"}
    assert max(first.values(), key=lambda row: row["sort_order"])["key"] == "pz_shortcuts"
    assert first["pz_shortcuts"]["is_enabled"]
    assert by_key(sara()) == first


def test_a_person_switches_it_off_and_moves_it(person, shortcuts):
    sara, omar = person("sara@example.com"), person("omar@example.com")
    sara(), omar()
    sara("pz_shortcuts", is_enabled=False)
    sara("pz_shortcuts", sort_order=12.5)
    mine = by_key(sara())["pz_shortcuts"]
    assert (mine["is_enabled"], mine["sort_order"]) == (False, 12.5)
    assert by_key(omar())["pz_shortcuts"]["is_enabled"], "everyone has their own"


def test_a_widget_that_comes_later_goes_above_what_the_person_ordered(person, monkeypatch):
    monkeypatch.setattr(home_widgets, "WIDGETS", {**home_widgets.WIDGETS})
    sara = person("sara@example.com")
    sara()
    sara("recents", sort_order=5000)
    home_widgets.register("pz_test", default_enabled=False)
    new = by_key(sara())["pz_test"]
    assert (new["sort_order"], new["is_enabled"]) == (5001, False)


def test_without_shortcuts_there_is_no_widget(person, shortcuts, workspace):
    sara = person("sara@example.com")
    sara()
    branding.update(workspace.owner, {"home_shortcuts": []})
    assert by_key(sara()).keys() == PLANES
    assert by_key(person("omar@example.com")()).keys() == PLANES


def test_a_widget_can_be_for_some_people_only(person, monkeypatch):
    monkeypatch.setitem(home_widgets.WIDGETS, "pz_test", (True, lambda user: user.email == "omar@example.com"))
    assert "pz_test" not in by_key(person("sara@example.com")())
    assert "pz_test" in by_key(person("omar@example.com")())
