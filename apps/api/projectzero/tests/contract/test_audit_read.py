# SPDX-License-Identifier: AGPL-3.0-only

import csv
import io
import re
import uuid
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import audit, i18n
from projectzero.core.audit import read, views
from projectzero.core.audit_models import AuditEntry
from projectzero.org import audience, changes, departments, grants, people, roles, teams
from projectzero.tests.give import ORG, give, lend
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("audit")]

URL = "/api/pz/audit/"
HIDDEN = {"id", "at", "action", "action_label", "place", "target_ref", "redacted"}
SHOWN = HIDDEN | {"actor", "sentence", "ip", "reason", "before", "after", "ai_assisted", "via", "can_open"}


@pytest.fixture
def person(make_user):
    """A person with a name, and what they are given as {role or permissions: place}."""

    def make(name, *given, **kw):
        user = make_user(f"{name.lower()}@example.com", first_name=name, display_name=name, **kw)
        for role, place in given:
            give(user, role, place)
        return user

    return make


@pytest.fixture
def project(workspace):
    def make(code, name):
        made = Project.objects.create(name=name, identifier=code, workspace=workspace, network=0)
        State.objects.create(name="Todo", project=made, default=True)
        made.place = {"project": made.id}
        return made

    return make


@pytest.fixture
def web(project):
    return project("WEB", "Website")


@pytest.fixture
def sara(person, web):
    """Works in the project, and deletes an item there."""
    return person("Sara", ("manager", web.place))


@pytest.fixture
def huda(person):
    """An org admin without a role in any project."""
    return person("Huda", ("admin", ORG))


@pytest.fixture
def omar(person, web):
    """Reads the project and the log."""
    return person("Omar", ("reader", web.place), (["org.audit.read"], ORG))


@pytest.fixture
def deleted(sara, web):
    """Sara's deletion of WEB-1, as Plane's page asks for it."""
    item = Issue.objects.create(name="Salary of the new director", project=web)
    client = Client(REMOTE_ADDR="203.0.113.9")
    client.force_login(sara)
    assert client.delete(f"/api/workspaces/northwind/projects/{web.id}/issues/{item.id}/").status_code == 204
    return AuditEntry.objects.get(action="work_item.deleted")


@pytest.fixture
def ask():
    """The answer to one person, with the filters given."""

    def run(viewer, path="", status=200, **filters):
        client = Client()
        client.force_login(viewer)
        answer = client.get(f"{URL}{path}", filters)
        assert answer.status_code == status, answer.content
        return answer.json()

    return run


@pytest.fixture
def export():
    """The rows of the file that one person gets, by the names of the columns."""

    def run(viewer, **filters):
        client = Client()
        client.force_login(viewer)
        answer = client.get(f"{URL}export/", filters)
        assert answer.status_code == 200, answer.content
        assert answer["Content-Type"] == "text/csv; charset=utf-8"
        text = b"".join(answer.streaming_content).decode("utf-8-sig")
        header, *rows = csv.reader(io.StringIO(text))
        assert header == [i18n.t(f"audit.column.{name}", i18n.locale_of(viewer)) for name in views.COLUMNS]
        return [dict(zip(views.COLUMNS, row)) for row in rows]

    return run


def write(action, actor, **entry):
    return audit.record(action, actor=actor, **entry)


# Who sees what


def test_an_item_that_the_reader_may_not_open_is_time_action_place_and_number(ask, huda, web, deleted):
    assert ask(huda)["results"] == [
        {
            "id": deleted.id,
            "at": deleted.at.isoformat(timespec="microseconds").replace("+00:00", "Z"),
            "action": "work_item.deleted",
            "action_label": "Work item deleted",
            "place": {"kind": "project", "id": str(web.id), "label": None},
            "target_ref": "WEB-1",
            "redacted": True,
        }
    ]


def test_who_may_open_the_project_sees_the_entry_in_full(ask, omar, sara, web, deleted):
    [entry] = ask(omar)["results"]
    assert entry.keys() == SHOWN
    assert (entry["redacted"], entry["can_open"]) == (False, False), "a deleted item cannot be opened"
    assert entry["actor"] == {"id": str(sara.id), "display_name": "Sara"}
    assert entry["sentence"] == "Sara deleted the work item WEB-1."
    assert entry["place"] == {"kind": "project", "id": str(web.id), "label": "Website"}
    assert (entry["ip"], entry["reason"], entry["before"], entry["after"]) == ("203.0.113.9", "", None, None)


@pytest.mark.parametrize("by", ["actor", "ip", "target"])
def test_a_filter_does_not_give_away_who_it_was(ask, export, huda, omar, sara, deleted, by):
    """The hidden entry would be known to be Sara's."""
    secret = {"actor": sara.id, "ip": "203.0.113.9", "target": f"work_item:{deleted.target_id}"}[by]
    answer = ask(huda, **{by: secret})
    assert (answer["results"], answer["total_count"], answer["next_page_results"]) == ([], 0, False)
    assert export(huda, **{by: secret}) == []
    assert ask(huda, **{by: secret}, action="work_item.deleted")["total_count"] == 0
    assert [entry["target_ref"] for entry in ask(omar, **{by: secret})["results"]] == ["WEB-1"]


def test_the_other_filters_apply_to_hidden_entries_too(ask, export, huda, web, deleted):
    hour = timedelta(hours=1)
    for filters in (
        {"action": "work_item.deleted"},
        {"target": "web-1"},
        {"place": f'{{"project": "{web.id}"}}'},
        {"from": (deleted.at - hour).isoformat(), "to": (deleted.at + hour).isoformat()},
    ):
        # The exports before this one are in the log too.
        [entry] = [entry for entry in ask(huda, **filters)["results"] if entry["redacted"]]
        assert entry.keys() == HIDDEN
        assert [row["target_ref"] for row in export(huda, **filters) if row["redacted"]] == ["WEB-1"]


def test_the_size_of_a_page_does_not_give_hidden_entries_away(ask, huda, sara, web, deleted):
    for _ in range(3):
        write("team.created", sara)
        write("work_item.deleted", sara, target_id=uuid.uuid4(), target_ref="WEB-2", project_id=web.id)
    page = ask(huda, actor=sara.id, per_page=2)
    assert [entry["action"] for entry in page["results"]] == ["team.created"] * 2
    assert (page["total_count"], page["next_page_results"]) == (3, True)
    rest = ask(huda, actor=sara.id, per_page=2, cursor=page["next_cursor"])
    assert (len(rest["results"]), rest["next_page_results"]) == (1, False)


def test_a_project_that_the_reader_may_not_open_is_hidden_too(ask, huda, omar, sara, web):
    entry = {"target_id": web.id, "target_ref": "WEB", "project_id": web.id, "after": {"settings": ["cycle_view"]}}
    write("project.settings_changed", sara, **entry)
    [hidden], [shown] = ask(huda)["results"], ask(omar)["results"]
    assert hidden.keys() == HIDDEN and hidden["target_ref"] == "WEB"
    assert shown["sentence"] == "Sara changed settings of the project Website: Cycles."
    assert shown["can_open"] is True
    assert ask(huda, actor=sara.id)["results"] == []


def test_an_entry_with_the_number_of_a_request_is_about_an_item(ask, huda, omar, sara):
    """Whatever its type is called, and in the department that keeps the request."""
    with changes.change(huda) as ch:
        it = departments.create(ch, code="IT", name_en="IT", name_ar="تقنية المعلومات")
    write("export.requested", sara, target_ref="IT-142", department_id=it.id)
    write("export.requested", sara, private=True)
    for reader in (huda, omar):
        assert [entry.keys() for entry in ask(reader, action="export.requested")["results"]] == [HIDDEN] * 2
    assert ask(huda, target="IT-142")["results"][0]["place"] == {"kind": "department", "id": str(it.id), "label": "IT"}


@pytest.mark.feature("access")
def test_emergency_access_opens_the_entries_of_that_item_only(ask, huda, sara, web):
    items = [Issue.objects.create(name="Secret", project=web) for _ in range(2)]
    for item in items:
        ref = f"WEB-{item.sequence_id}"
        write("work_item.deleted", sara, target_id=item.id, target_ref=ref, project_id=web.id)
    lend(huda, items[0].id)
    hidden, shown = ask(huda)["results"]
    assert (hidden["target_ref"], hidden.keys()) == ("WEB-2", HIDDEN)
    assert (shown["target_ref"], shown["can_open"], shown["actor"]["display_name"]) == ("WEB-1", True, "Sara")
    assert shown["place"]["label"] is None, "they may open one item, not the project"


def test_only_who_may_read_the_log_gets_it(ask, sara):
    assert ask(sara, status=403)["code"] == "forbidden"
    client = Client()
    client.force_login(sara)
    assert client.get(f"{URL}export/").status_code == 403


@pytest.mark.feature("audit")
def test_nothing_can_be_changed_or_deleted(huda, deleted):
    client = Client()
    client.force_login(huda)
    for url in (URL, f"{URL}export/"):
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            assert client.generic(method, url, "{}", content_type="application/json").status_code == 405


# What an entry says


def test_the_names_that_the_reader_may_know(ask, huda, omar, sara, person, web):
    """The org admin gives roles in a project without being told which one. Who only reads the log is told less."""
    lina = person("Lina")
    with changes.change(huda, "She left") as ch:
        design = teams.create(ch, name_en="Design", name_ar="التصميم")
        teams.add_member(ch, design, lina)
        both = audience.make([{"kind": "person", "id": sara.id}, {"kind": "team", "id": design.id}])
        grants.grant(ch, roles.builtin("reader"), both, web.place)
        people.set_manager(ch, lina.pz_person, sara)

    def said(reader):
        return {entry["action"]: entry for entry in ask(reader)["results"]}

    by_huda, by_omar = said(huda), said(omar)
    assert [entry["sentence"] for entry in by_huda.values()] == [
        "Huda changed the manager of Lina.",
        "Huda gave the role Reader in a project to Design, Sara.",
        "Huda added Lina to the team Design.",
        "Huda created the team Design.",
    ]
    assert by_omar["grant.created"]["sentence"] == "Huda gave the role Reader in Website to Sara, a team."
    assert by_omar["team.member_added"]["sentence"] == "Huda added Lina to a team."
    granted = {value["key"]: value["value"] for value in by_huda["grant.created"]["after"]}
    assert granted == {
        "role_id": "Reader",
        "audience_id": "Design, Sara",
        "place": "a project",
        "permissions": ["project.read", "type.requests.read"],
    }
    assert by_huda["person.manager_changed"]["before"] == [{"key": "manager_id", "label": "Manager", "value": None}]
    assert by_huda["person.manager_changed"]["after"] == [{"key": "manager_id", "label": "Manager", "value": "Sara"}]
    assert by_huda["person.manager_changed"]["reason"] == "She left"


def test_values_with_parts(ask, huda, sara, web):
    with changes.change(huda) as ch:
        design = teams.create(ch, name_en="Design")
    viewer = roles.builtin("reader").id
    place = {"project": str(web.id)}
    link = {"title_en": "Help", "title_ar": "", "url": "https://help.example.com"}
    after = {"manager": sara.id, "teams": [design.id], "grants": [{"role": viewer, "place": place}]}
    write("person.invited", huda, after=after)
    write("invitation.accepted", huda, after={"user_id": sara.id, "left_out": [design.id, uuid.uuid4()]})
    write("branding.changed", huda, after={"help_links": [link], "favicon": True, "product_name": "Desk"})
    grown = [
        {"kind": "permissions", "place": place, "permissions": ["project.read"]},
        {"kind": "team", "id": design.id},
        {"kind": "manages", "id": sara.id},
    ]
    write("access.self_granted", huda, target_id=huda.id, reason="Cover", after={"grows": grown})
    found = {entry["action"]: entry["after"] for entry in ask(huda)["results"]}
    values = {action: {value["key"]: value["value"] for value in after} for action, after in found.items() if after}
    assert values == {
        "person.invited": {"manager": "Sara", "teams": ["Design"], "grants": ["Reader, a project"]},
        "invitation.accepted": {"user_id": "Sara", "left_out": ["Design", "something whose name is not shown"]},
        "branding.changed": {
            "help_links": ["https://help.example.com, Help"],
            "favicon": "Yes",
            "product_name": "Desk",
        },
        "access.self_granted": {
            "grows": ["Permissions: a project, project.read", "Team: Design", "Manages: Sara"],
        },
    }


def test_in_arabic_and_by_the_system(ask, person, sara, web):
    nour = person("Nour", ("admin", ORG), language="ar")
    with changes.change(nour) as ch:
        departments.create(ch, code="IT", name_en="IT", name_ar="تقنية المعلومات")
    write(
        "email.settings_changed", None, after={"keys": ["EMAIL_HOST", "X_NEW"], "EMAIL_HOST": "relay"}, ai_assisted=True
    )
    by_system, default, by_nour = ask(nour)["results"]
    assert default["action"] == "grant.created", "a new department's members read it"
    assert by_nour["sentence"] == "Nour: إنشاء القسم تقنية المعلومات."
    assert by_nour["action_label"] == "إنشاء قسم"
    assert (by_system["actor"], by_system["ai_assisted"]) == (None, True)
    assert by_system["sentence"] == "النظام: تغيير إعدادات البريد: الخادم، X_NEW."


@pytest.mark.parametrize("locale", i18n.LOCALES)
def test_every_action_and_every_key_has_its_texts(locale):
    texts = i18n.catalogue(locale, "audit")
    for name, action in audit.ACTIONS.items():
        assert f"action.{name}" in texts
        filled = {"actor": "", "target": "", "place": "", **dict.fromkeys(action.keys, "")}
        assert re.findall(r"\{(\w+)\}", texts[f"sentence.{name}"]), name
        texts[f"sentence.{name}"].format(**filled)
        assert {key for key in action.keys if f"key.{key}" not in texts} == set(), name
    named_elsewhere = {"setting", "action", "status", "area"}
    assert {held for held in read.HOLDS.values() if f"thing.{held}" not in texts} == named_elsewhere


def test_every_action_is_offered_as_a_filter(ask, huda, person):
    def offered(reader):
        return {each["name"]: each["label"] for each in ask(reader, "actions/")["results"]}

    assert offered(huda).keys() == audit.ACTIONS.keys()
    assert offered(huda)["grant.created"] == "Role given"
    assert list(offered(huda).values()) == sorted(offered(huda).values())
    assert offered(person("Nour", ("admin", ORG), language="ar"))["department.created"] == "إنشاء قسم"
    assert ask(person("Omar"), "actions/", status=403)["code"] == "forbidden"


def test_the_cost_does_not_grow_with_the_entries(ask, huda, person, web, django_assert_max_num_queries):
    def more(number):
        with changes.change(huda, "x") as ch:
            team = teams.create(ch, name_en=f"Team {number}")
            teams.add_member(ch, team, person(f"P{number}"))
            grants.grant(ch, roles.builtin("reader"), audience.make([{"kind": "team", "id": team.id}]), web.place)

    more(0)
    with django_assert_max_num_queries(60) as one:
        ask(huda)
    for number in range(1, 5):
        more(number)
    with django_assert_max_num_queries(len(one)):
        assert ask(huda)["total_count"] == 15


# Filters


def test_what_can_be_asked_for(ask, huda, sara):
    with changes.change(huda) as ch:
        design = teams.create(ch, name_en="Design")
        teams.create(ch, name_en="Sales")
        it = departments.create(ch, code="IT", name_en="IT")
    write("team.deleted", sara)

    def found(**filters):
        return [entry["action"] for entry in ask(huda, **filters)["results"]]

    expected = ["team.deleted", "grant.created", "department.created", "team.created", "team.created"]
    assert found() == expected, "the newest first, with the default grant of the new department"
    assert found(actor=sara.id) == ["team.deleted"]
    assert found(target=f"team:{design.id}") == ["team.created"]
    assert found(place=f'{{"department": "{it.id}"}}') == ["grant.created", "department.created"]
    assert found(place='{"organization": true}') == ["team.deleted", "team.created", "team.created"]
    assert found(**{"from": (timezone.now() + timedelta(hours=1)).isoformat()}) == []
    assert found(action="", actor="", to=timezone.now().isoformat()) == found(), "an empty filter is none"
    for name, value in {"actor": "x", "action": "x.y", "place": "{}", "from": "x", "to": "x", "ip": "x"}.items():
        assert list(ask(huda, status=422, **{name: value})["details"]["fields"]) == [name]


# The file


@pytest.mark.feature("audit")
def test_a_hidden_entry_has_empty_cells_in_the_file(export, huda, omar, deleted):
    [hidden] = export(huda)
    assert {name for name, cell in hidden.items() if cell} == HIDDEN - {"action"}
    assert (hidden["place"], hidden["target_ref"], hidden["redacted"]) == ("a project", "WEB-1", "Yes")
    [shown] = export(omar, action="work_item.deleted")
    assert (shown["actor"], shown["ip"], shown["redacted"]) == ("Sara", "203.0.113.9", "")
    assert shown["at"] == deleted.at.isoformat(timespec="seconds")


@pytest.mark.feature("audit")
def test_an_export_is_recorded_with_its_filters(ask, export, huda, sara):
    write("team.created", sara)
    [row] = export(huda, actor=sara.id, **{"from": "2026-01-01T00:00:00Z"})
    assert row["sentence"] == "Sara created a team.", "without the entry about this export"
    entry = ask(huda)["results"][0]
    assert entry["sentence"] == "Huda exported the audit log."
    assert {value["label"]: value["value"] for value in entry["after"]} == {
        "Person": "Sara",
        "From": "2026-01-01T00:00:00Z",
    }


@pytest.mark.feature("audit")
def test_the_cells_are_texts_and_no_formulas(export, huda, person):
    mallory = person("=1+1")
    write("person.manager_changed", mallory, before={"manager_id": None}, after={"manager_id": mallory.id})
    [row] = export(huda)
    assert row["actor"] == row["sentence"][:5] == "'=1+1"
    assert (row["before"], row["after"]) == ("Manager: ", "Manager: =1+1")


@pytest.mark.feature("audit")
def test_a_file_has_a_limit(ask, huda, sara, monkeypatch):
    monkeypatch.setattr(views, "MOST_ROWS", 1)
    for _ in range(2):
        write("team.created", sara)
    client = Client()
    client.force_login(huda)
    answer = client.get(f"{URL}export/")
    assert (answer.status_code, answer.json()["code"]) == (422, "range_too_large")
    assert answer.json()["details"] == {"rows": 2, "limit": 1}
    assert ask(huda)["total_count"] == 2, "a refused export is not recorded"
