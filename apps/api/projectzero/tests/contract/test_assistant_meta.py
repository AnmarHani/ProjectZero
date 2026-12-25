# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from django.test import Client

from projectzero.ai import check, limits
from projectzero.ai.assistant import meta
from projectzero.tests.ai import put
from projectzero.tests.give import ORG, give, lend
from plane.db.models import Issue, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]

URL = "/api/pz/assistant/meta/"
SERVER = {"address": "http://10.0.0.5:8080", "model": "small"}


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com")


@pytest.fixture
def ask(sara):
    put(LLM_ENABLED="1", LLM_BASE_URL=SERVER["address"], LLM_MODEL=SERVER["model"])
    client = Client()
    client.force_login(sara)
    return lambda: client.get(URL)


@pytest.fixture
def project(workspace):
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


def test_before_a_test_the_speed_is_not_known(ask):
    assert ask().json() == {
        "speed": "unknown",
        "plan_seconds": None,
        "max_steps": 50,
        "left_this_hour": 30,
        "places": {"can_add": False},
        "actions": ["personal.create"],
    }


@pytest.mark.parametrize(
    "each_second, band, plan_seconds", [(0.5, "slow", 152), (1, "usable", 82), (3, "usable", 35), (20, "fast", 16)]
)
def test_the_speed_that_the_test_measured(ask, each_second, band, plan_seconds):
    report = {**SERVER, **check.speed(12, 12, 12 / each_second)}
    put(LLM_LAST_TEST=json.dumps(report))
    assert (report["words_per_second"], report["band"]) == (each_second, band)
    assert (ask().json()["speed"], ask().json()["plan_seconds"]) == (band, plan_seconds)
    assert meta.speed() == (band, plan_seconds)
    put(LLM_MODEL="another")
    assert meta.speed() == ("unknown", None), "it was about another model"


def test_a_report_from_before_there_were_bands(ask):
    put(LLM_LAST_TEST=json.dumps({**SERVER, "words_per_second": 3.0}))
    assert (ask().json()["speed"], ask().json()["plan_seconds"]) == ("unknown", None)


def test_what_is_left_of_the_hour(ask, sara):
    put(LLM_PER_PERSON_HOURLY="2")
    for left in (2, 1, 0):
        assert ask().json()["left_this_hour"] == left
        if left:
            limits.check_hourly(sara.id)


def test_whether_the_person_can_add_work_items_somewhere(ask, sara, project):
    def can_add():
        return ask().json()["places"]["can_add"]

    item = Issue.objects.create(name="Boxes", project=project, workspace=project.workspace)
    lend(sara, item.id)
    give(sara, "admin", ORG)
    give(sara, "reader", {"project": project.id})
    assert not can_add(), "reading is not enough"
    give(sara, "editor", {"project": project.id})
    assert can_add()


@pytest.mark.feature("assistant")
def test_off(ask):
    put(LLM_ENABLED="0")
    assert (ask().status_code, ask().json()["code"]) == (409, "ai_off")


def test_only_for_people_who_are_signed_in():
    assert Client().get(URL).status_code == 401
