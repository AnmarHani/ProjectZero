# SPDX-License-Identifier: AGPL-3.0-only

import copy
import uuid
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from django.db import transaction
from django.utils import timezone

from projectzero.core import calendar
from projectzero.core.audit_models import AuditEntry
from projectzero.items.effort_models import Effort
from projectzero.items.team_work_models import TeamWork
from projectzero.items import values
from projectzero.items.field_models import Field, FieldOption, FieldRole, Value
from projectzero.org import changes, departments, roles, teams
from projectzero.org.access import usage
from projectzero.org.models import Folder, ProjectPlace
from projectzero.proj.template_models import Template, TemplateVersion
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give, take
from projectzero.core.permissions import PROJECT_READ
from projectzero.core.job_models import Job
from projectzero.proj.template_models import MadeFrom, TemplateRun
from projectzero.proj.time_models import TimeEntry
from projectzero.proj.tpl import examples, runs
from plane.db.models import (
    Cycle,
    CycleIssue,
    Issue,
    IssueActivity,
    IssueAssignee,
    IssueComment,
    IssueLabel,
    IssueReaction,
    IssueRelation,
    Label,
    Notification,
    Profile,
    Project,
    State,
    User,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("templates")]


@pytest.fixture(autouse=True)
def without_examples(request, monkeypatch):
    """The examples are made the first time the list is asked for. The tests of the list are clearer without them;
    those about the examples ask for `with_examples`."""
    if "with_examples" not in request.fixturenames:
        monkeypatch.setattr(examples, "ensure", lambda: None)


@pytest.fixture
def with_examples(monkeypatch):
    monkeypatch.setattr(examples, "_checked", False)


def new(kind="work_item", en="Onboarding", ar=""):
    return {"kind": kind, "name": {"en": en, "ar": ar}}


@pytest.fixture
def org(workspace, make_user):
    """IT has the folder Support with the project Intranet, and the list Daily checks outside the folder.

    Sara and Lina are members of Intranet, Omar manages it, Dana is a member of Daily checks, Huda manages IT, Adam
    manages the organization's settings, and Zaid has nothing. Lina is in the team Networks."""
    people = {
        name: make_user(f"{name.lower()}@example.com", display_name=name)
        for name in ("Sara", "Lina", "Omar", "Dana", "Huda", "Adam", "Zaid")
    }
    with changes.change(workspace.owner) as ch:
        it = departments.create(ch, code="IT", name_en="IT", name_ar="تقنية المعلومات")
        networks = teams.create(ch, name_en="Networks")
        teams.add_member(ch, networks, people["Lina"])
    with changes.automatic():
        support = Folder.objects.create(department=it, name_en="Support", name_ar="الدعم")
    intranet = Project.objects.create(name="Intranet", identifier="INTRA", workspace=workspace, network=0)
    checks = Project.objects.create(name="Daily checks", identifier="CHECK", workspace=workspace, network=0)
    with changes.automatic():
        ProjectPlace.objects.create(project=intranet, department=it, folder=support)
        ProjectPlace.objects.create(project=checks, department=it, kind="list")
    for name in ("Sara", "Lina"):
        give(people[name], "editor", {"project": intranet.id})
    give(people["Omar"], "manager", {"project": intranet.id})
    give(people["Dana"], "editor", {"project": checks.id})
    give(people["Huda"], "manager", {"department": it.id})
    give(people["Adam"], "admin", ORG)
    return SimpleNamespace(
        it=it,
        support=support,
        networks=networks,
        intranet=intranet,
        checks=checks,
        call={name: caller(user) for name, user in people.items()},
        **people,
    )


@pytest.fixture
def working_monday_to_friday(org):
    found = org.call["Adam"](
        "PUT",
        "settings/working-days/",
        {
            "week_starts": 0,
            "working_days": [0, 1, 2, 3, 4],
            "holidays": [{"on": "2027-01-11", "name": {"en": "Office closed"}}],
        },
    )
    assert found.status_code == 200, found.json()
    return date(2027, 1, 7)


def made(org, person, body=None):
    found = org.call[person]("POST", "templates/", body or new())
    assert found.status_code == 201, found.json()
    return found.json()


def shared(org, person, template, audience=(), places=()):
    body = {"audience": list(audience), "places": list(places)}
    return org.call[person]("PUT", f"templates/{template['id']}/sharing/", body)


def team(org):
    return {"kind": "team", "id": str(org.networks.id)}


def place(kind, id=None):
    return {"kind": kind} if id is None else {"kind": kind, "id": str(id)}


def listed(org, person, query=""):
    found = org.call[person]("GET", f"templates/{query}")
    assert found.status_code == 200, found.json()
    return [row["name"]["label"] for row in found.json()["results"]]


def status(org, person, method, address, body=None):
    with transaction.atomic():
        found = org.call[person](method, address, body).status_code
        transaction.set_rollback(True)
    return found


def test_a_new_template_is_private_with_an_empty_draft(org):
    body = new(en="Onboarding", ar="تهيئة موظف") | {"description": {"en": "For new staff", "ar": ""}}
    template = made(org, "Sara", body)
    assert template["kind"] == "work_item"
    assert template["name"] == {"en": "Onboarding", "ar": "تهيئة موظف", "label": "Onboarding"}
    assert template["description"]["label"] == "For new staff"
    assert template["owner"] == {"id": str(org.Sara.id), "display_name": "Sara"}
    assert (template["mine"], template["example"], template["version"], template["has_draft"]) == (
        True,
        False,
        None,
        True,
    )
    nowhere = {"everyone": False, "people": 0, "places": 0}
    assert template["sharing"] == {"state": "private", "reach": nowhere, "audience": [], "places": []}
    assert template["can"] == {"use": False, "change": True, "share": True, "delete": True, "hide": False}
    assert template["draft"]["format"] == 1 and template["draft"]["kind"] == "work_item"
    assert template["draft"]["items"] == [] and template["draft_rev"] == 0
    assert template["payload"] is None
    assert listed(org, "Sara") == ["Onboarding"]
    # Nobody else knows of it, not even who manages the organization.
    for person in ("Lina", "Omar", "Adam"):
        assert listed(org, person) == []
        assert org.call[person]("GET", f"templates/{template['id']}/").status_code == 404
    # Nothing is recorded for a private template.
    assert not AuditEntry.objects.filter(action__startswith="template.").exists()


@pytest.mark.parametrize(
    ("body", "field", "code"),
    [
        ({"kind": "job", "name": {"en": "x"}}, "kind", "invalid_choice"),
        ({"kind": "cycle", "name": {"en": " ", "ar": ""}}, "name", "no_name"),
        ({"kind": "cycle"}, "name", "required"),
        ({"kind": "cycle", "name": {"en": "x" * 256}}, "name", "max_length"),
    ],
)
def test_a_template_needs_a_kind_and_a_name(org, body, field, code):
    found = org.call["Sara"]("POST", "templates/", body)
    assert refusal(found) == (422, "invalid_template")
    assert found.json()["details"]["fields"] == {field: code}


def test_who_may_do_what_with_a_template_shared_with_a_team(org):
    """The owner does everything. Whoever it is shared with reads and duplicates it, and for anybody else it does
    not exist."""
    template = made(org, "Sara")
    assert shared(org, "Sara", template, [team(org)]).status_code == 200
    one = f"templates/{template['id']}/"
    rights = [
        ("read", "GET", one, None, (200, 200, 404)),
        ("rename", "PATCH", one, {"name": {"en": "Joiners"}}, (200, 403, 404)),
        ("share", "PUT", f"{one}sharing/", {"audience": [], "places": []}, (200, 403, 404)),
        ("duplicate", "POST", f"{one}duplicate/", None, (201, 201, 404)),
        ("delete", "DELETE", one, None, (204, 403, 404)),
    ]
    people = ("Sara", "Lina", "Zaid")
    found = {name: tuple(status(org, person, *call) for person in people) for name, *call, _ in rights}
    assert found == {name: statuses for name, *_, statuses in rights}
    assert refusal(org.call["Lina"]("PATCH", one, {"name": {"en": "x"}})) == (403, "cannot_change_template")


def test_a_stranger_cannot_tell_a_template_from_none(org):
    template = made(org, "Sara")
    for method, end, body in (
        ("GET", "", None),
        ("PATCH", "", {"name": {"en": "x"}}),
        ("DELETE", "", None),
        ("PUT", "sharing/", {"audience": [], "places": []}),
        ("POST", "duplicate/", None),
    ):
        there, nowhere = (
            org.call["Zaid"](method, f"templates/{id}/{end}", body) for id in (template["id"], uuid.uuid4())
        )
        assert (there.status_code, there.json()) == (nowhere.status_code, nowhere.json()) == (404, nowhere.json())


def test_a_reader_learns_nothing_of_who_else_has_it(org):
    template = made(org, "Sara")
    people = [team(org), {"kind": "person", "id": str(org.Dana.id)}]
    found = shared(org, "Sara", template, people, [place("project", org.intranet.id)]).json()
    assert found["sharing"]["state"] == "shared"
    # Its owner learns how far it reaches: Dana, and Lina through Networks, in one place.
    assert found["sharing"]["reach"] == {"everyone": False, "people": 2, "places": 1}
    assert [entry["label"] for entry in found["sharing"]["audience"]] == ["Dana", "Networks"]
    assert found["sharing"]["places"] == [{"kind": "project", "id": str(org.intranet.id), "label": "Intranet"}]
    # Dana reads it as a person of the audience, but cannot read Intranet, so she does not learn of it either.
    for_dana = org.call["Dana"]("GET", f"templates/{template['id']}/").json()
    assert for_dana["sharing"] == {"state": "shared", "reach": None, "audience": [], "places": []}
    assert "draft" not in for_dana and "draft_rev" not in for_dana
    # Lina reads Intranet, so she sees that it is shared there.
    for_lina = org.call["Lina"]("GET", f"templates/{template['id']}/").json()
    assert for_lina["sharing"]["places"] == found["sharing"]["places"]
    assert for_lina["sharing"]["audience"] == [] and for_lina["sharing"]["reach"] is None
    # Shared with everyone, or offered in the organization, it reaches everyone.
    everyone = shared(org, "Sara", template, [{"kind": "everyone"}]).json()
    assert everyone["sharing"]["reach"] == {"everyone": True, "people": 0, "places": 0}
    whole = shared(org, "Adam", made(org, "Adam"), places=[place("organization")]).json()
    assert whole["sharing"]["reach"] == {"everyone": True, "people": 0, "places": 1}


def test_sharing_with_a_place_needs_the_right_there(org):
    """Adding work items to a project or list, running a department, and for the organization managing its
    settings. A place where the person lacks it does not exist for them."""
    with changes.automatic():
        root = Folder.objects.create(name_en="Shared")
    give(org.Huda, "manager", {"folder": root.id})
    give(org.Sara, "editor", {"folder": root.id})
    cases = [
        ("Sara", place("folder", root.id), 404),
        ("Huda", place("folder", root.id), 200),
        ("Sara", place("project", org.intranet.id), 200),
        ("Sara", place("project", org.checks.id), 404),
        ("Sara", place("department", org.it.id), 404),
        ("Sara", place("folder", org.support.id), 404),
        ("Sara", place("organization"), 404),
        ("Huda", place("department", org.it.id), 200),
        ("Huda", place("folder", org.support.id), 200),
        ("Adam", place("organization"), 200),
        ("Adam", place("department", uuid.uuid4()), 404),
        ("Sara", place("project", uuid.uuid4()), 404),
    ]
    templates = {person: made(org, person) for person in ("Sara", "Huda", "Adam")}
    found = [
        (
            person,
            where,
            status(
                org, person, "PUT", f"templates/{templates[person]['id']}/sharing/", {"audience": [], "places": [where]}
            ),
        )
        for person, where, _ in cases
    ]
    assert found == cases


def test_a_template_shared_with_a_place_reaches_whoever_reads_inside_it(org):
    """Shared with IT, it reaches the readers of Intranet and of Daily checks. Shared with the folder Support, only
    those of Intranet."""
    department = made(org, "Huda", new(en="For all of IT"))
    folder = made(org, "Huda", new(en="For Support"))
    assert shared(org, "Huda", department, places=[place("department", org.it.id)]).status_code == 200
    assert shared(org, "Huda", folder, places=[place("folder", org.support.id)]).status_code == 200
    assert sorted(listed(org, "Sara")) == ["For Support", "For all of IT"]
    assert listed(org, "Dana") == ["For all of IT"]
    assert listed(org, "Zaid") == []
    for_dana = org.call["Dana"]("GET", f"templates/{department['id']}/").json()
    assert for_dana["sharing"]["places"] == [{"kind": "department", "id": str(org.it.id), "label": "IT"}]


def test_whoever_runs_a_place_it_is_shared_with_may_change_it(org):
    """Omar manages Intranet, so he looks after what is shared there: he reads the draft and the audience, changes,
    shares and deletes it. Lina only adds work items there."""
    template = made(org, "Sara")
    shared(org, "Sara", template, [team(org)], [place("project", org.intranet.id)])
    for_omar = org.call["Omar"]("GET", f"templates/{template['id']}/").json()
    assert for_omar["can"] == {"use": False, "change": True, "share": True, "delete": True, "hide": False}
    assert for_omar["draft"]["kind"] == "work_item"
    assert [entry["label"] for entry in for_omar["sharing"]["audience"]] == ["Networks"]
    assert org.call["Lina"]("GET", f"templates/{template['id']}/").json()["can"]["change"] is False
    changed = org.call["Omar"]("PATCH", f"templates/{template['id']}/", {"name": {"en": "Joiners", "ar": ""}})
    assert changed.status_code == 200 and changed.json()["name"]["label"] == "Joiners"


def test_the_organization_reaches_everyone_who_reads_a_project(org):
    """Managing a department reaches its projects, so Huda reads it too; Zaid has no role and reads none."""
    template = made(org, "Adam", new(en="Expense claim"))
    assert shared(org, "Adam", template, places=[place("organization")]).status_code == 200
    found = {person: listed(org, person) for person in ("Sara", "Dana", "Huda", "Zaid")}
    assert found == {"Sara": ["Expense claim"], "Dana": ["Expense claim"], "Huda": ["Expense claim"], "Zaid": []}
    assert org.call["Sara"]("GET", f"templates/{template['id']}/").json()["sharing"]["places"] == [
        {"kind": "organization", "id": None, "label": "The whole organization"}
    ]


@pytest.mark.parametrize(
    ("audience", "code"),
    [
        ([{"kind": "team", "id": str(uuid.uuid4())}], "audience"),
        ([{"kind": "crowd"}], "audience"),
        ([], None),
    ],
)
def test_an_audience_must_name_people_who_exist(org, audience, code):
    template = made(org, "Sara")
    found = shared(org, "Sara", template, audience, [{"kind": "project"}] if code is None else [])
    assert refusal(found) == (422, "invalid_audience")
    assert list(found.json()["details"]["fields"]) == [code or "places"]


def test_whoever_shares_a_template_learns_what_sharing_shows(org):
    """The project it was saved from and the people it sets by name, for the sharing dialog. A reader learns neither."""
    template = made(org, "Sara")
    draft = onboarding(template["draft"])
    draft["items"][0]["assignees"] = [{"user": str(org.Omar.id)}]
    template = drafted(org, "Sara", template, draft)
    Template.objects.filter(id=template["id"]).update(source_project_id=org.intranet.id)
    assert shared(org, "Sara", template, [team(org)]).status_code == 200
    one = f"templates/{template['id']}/"
    found = org.call["Sara"]("GET", one).json()
    assert found["source_project"] == {"id": str(org.intranet.id), "name": "Intranet"}
    assert found["named_people"] == [{"id": str(org.Omar.id), "display_name": "Omar"}]
    read = org.call["Lina"]("GET", one)
    assert read.status_code == 200
    assert "source_project" not in read.json() and "named_people" not in read.json()
    # A project the sharer cannot open is not named to them.
    Template.objects.filter(id=template["id"]).update(source_project_id=org.checks.id)
    assert org.call["Sara"]("GET", one).json()["source_project"] == {"id": None, "name": None}


def test_sharing_is_recorded_with_ids_only(org):
    template = made(org, "Sara", new(en="Secret plan"))
    shared(org, "Sara", template, [team(org)], [place("project", org.intranet.id)])
    shared(org, "Sara", template, [team(org)], [place("project", org.intranet.id)])
    shared(org, "Sara", template, [], [])
    entries = list(AuditEntry.objects.filter(action="template.shared").order_by("at"))
    assert len(entries) == 2, "the same sharing again is no change"
    first, last = entries
    assert first.target_id == template["id"] and first.actor_id == org.Sara.id
    assert first.before == {
        "audience_id": None,
        "organization": False,
        "departments": [],
        "folders": [],
        "projects": [],
    }
    assert first.after["projects"] == [str(org.intranet.id)] and first.after["audience_id"]
    assert last.after == first.before
    assert "Secret" not in str([(entry.before, entry.after, entry.target_ref) for entry in entries])


def test_deleting_is_recorded_only_for_a_shared_template(org):
    private, other = made(org, "Sara"), made(org, "Sara")
    shared(org, "Sara", other, [team(org)])
    for template in (private, other):
        assert org.call["Sara"]("DELETE", f"templates/{template['id']}/").status_code == 204
    assert list(AuditEntry.objects.filter(action="template.deleted").values_list("target_id", flat=True)) == [
        other["id"]
    ]
    assert not Template.objects.exists()


def test_a_draft_is_saved_against_the_revision_it_was_read_at(org):
    template = made(org, "Sara")
    address = f"templates/{template['id']}/"
    draft = template["draft"] | {"items": [{"n": 1, "name": "Laptop"}]}
    saved = org.call["Sara"]("PATCH", address, {"draft": draft, "draft_rev": 0})
    assert saved.status_code == 200 and saved.json()["draft_rev"] == 1
    assert saved.json()["draft"]["items"] == [{"n": 1, "name": "Laptop"}]
    late = org.call["Sara"]("PATCH", address, {"draft": template["draft"], "draft_rev": 0})
    assert refusal(late) == (409, "stale_draft") and late.json()["details"] == {"draft_rev": 1}
    assert refusal(org.call["Sara"]("PATCH", address, {"draft": template["draft"]})) == (409, "stale_draft")
    wrong = org.call["Sara"]("PATCH", address, {"draft": draft | {"kind": "cycle"}, "draft_rev": 1})
    assert refusal(wrong) == (422, "invalid_template") and wrong.json()["details"]["fields"] == {"draft": "wrong_kind"}
    big = draft | {"items": [{"n": 1, "name": "x" * 1_000_000}]}
    assert refusal(org.call["Sara"]("PATCH", address, {"draft": big, "draft_rev": 1})) == (422, "template_too_big")
    # Renaming leaves the draft alone and needs no revision.
    renamed = org.call["Sara"]("PATCH", address, {"name": {"en": "", "ar": "تهيئة"}}).json()
    assert renamed["name"]["label"] == "تهيئة" and renamed["draft_rev"] == 1


def test_a_reader_gets_the_published_version_and_only_its_authors_an_older_one(org):
    template = made(org, "Sara")
    row = Template.objects.get(id=template["id"])
    payloads = [template["draft"] | {"items": [{"n": 1, "name": name}]} for name in ("First", "Second")]
    for number, payload in enumerate(payloads, start=1):
        row.current_version = TemplateVersion.objects.create(
            template=row, number=number, format=1, payload=payload, counts={"items": 1}, published_by=org.Sara
        )
    row.save()
    shared(org, "Sara", template, [team(org)])
    for_lina = org.call["Lina"]("GET", f"templates/{template['id']}/").json()
    assert for_lina["payload"] == payloads[1] and for_lina["version"]["number"] == 2
    assert for_lina["can"]["use"] is True and for_lina["counts"] == {"items": 1}
    assert org.call["Lina"]("GET", f"templates/{template['id']}/?version=1").status_code == 404
    older = org.call["Sara"]("GET", f"templates/{template['id']}/?version=1").json()
    assert older["payload"] == payloads[0]
    for wrong in ("3", "first"):
        assert org.call["Sara"]("GET", f"templates/{template['id']}/?version={wrong}").status_code == 404
    # A copy is made of what its maker may read: Lina copies the published version, Sara her draft.
    copy = org.call["Lina"]("POST", f"templates/{template['id']}/duplicate/").json()
    assert copy["mine"] is True and copy["sharing"]["state"] == "private" and copy["version"] is None
    assert copy["name"]["en"] == "Copy of Onboarding" and copy["draft"] == payloads[1]
    assert org.call["Sara"]("POST", f"templates/{template['id']}/duplicate/").json()["draft"] == template["draft"]


def test_the_list_finds_by_kind_origin_and_name(org):
    made(org, "Sara", new("work_item", "Onboarding", "تهيئة موظف"))
    made(org, "Sara", new("cycle", "Sprint"))
    theirs = made(org, "Lina", new("project", "Office move"))
    shared(org, "Lina", theirs, [{"kind": "person", "id": str(org.Sara.id)}])
    assert sorted(listed(org, "Sara")) == ["Office move", "Onboarding", "Sprint"]
    assert listed(org, "Sara", "?kind=cycle") == ["Sprint"]
    assert sorted(listed(org, "Sara", "?origin=mine")) == ["Onboarding", "Sprint"]
    assert listed(org, "Sara", "?origin=shared") == ["Office move"]
    assert listed(org, "Sara", "?origin=examples") == []
    assert listed(org, "Sara", "?q=موظف") == ["Onboarding"]
    assert listed(org, "Sara", "?q=office") == ["Office move"]
    for wrong in ("?kind=job", "?origin=everything", "?order=owner__email"):
        assert refusal(org.call["Sara"]("GET", f"templates/{wrong}")) == (422, "invalid_template")


def test_the_list_puts_what_was_used_last_first_and_comes_in_pages(org):
    Template.objects.bulk_create(
        Template(kind="work_item", name_en=f"Template {number:02}", owner=org.Sara) for number in range(52)
    )
    Template.objects.filter(name_en="Template 40").update(last_used_at=timezone.now(), uses=3)
    first = org.call["Sara"]("GET", "templates/").json()
    assert len(first["results"]) == 50 and first["next_cursor"] == "50"
    assert [row["name"]["label"] for row in first["results"][:2]] == ["Template 40", "Template 00"]
    assert first["results"][0]["uses"] == 3
    rest = org.call["Sara"]("GET", "templates/?cursor=50").json()
    assert [row["name"]["label"] for row in rest["results"]] == ["Template 50", "Template 51"]
    assert rest["next_cursor"] is None


def test_list_orders_visible_rows_before_paging_and_uses_the_display_name(org):
    Template.objects.bulk_create(
        Template(kind="work_item", name_en=f"Template {number:02}", owner=org.Sara) for number in range(52)
    )
    Template.objects.filter(name_en="Template 51").update(uses=10)
    Template.objects.create(kind="work_item", name_en="alpha", owner=org.Sara)
    Template.objects.create(kind="work_item", name_ar="خاص", owner=org.Sara)
    Template.objects.create(kind="work_item", name_en="A secret", owner=org.Lina, uses=500)
    assert listed(org, "Sara", "?order=uses")[:2] == ["Template 51", "alpha"]
    assert listed(org, "Sara", "?order=name")[0] == "alpha"
    assert listed(org, "Sara", "?order=uses&cursor=50") == ["Template 48", "Template 49", "Template 50", "خاص"]
    assert listed(org, "Sara", "?order=name&q=template&cursor=50") == ["Template 50", "Template 51"]


def test_in_a_project_its_templates_come_first_and_only_kinds_used_there(org):
    """Shared with Intranet or its folder first. A Project template is never offered inside a project, and a list
    has no cycles."""
    mine = made(org, "Sara", new(en="A private one"))
    there = made(org, "Sara", new(en="Z for Intranet"))
    shared(org, "Sara", there, places=[place("project", org.intranet.id)])
    support = made(org, "Huda", new(en="Y for Support"))
    shared(org, "Huda", support, places=[place("folder", org.support.id)])
    made(org, "Sara", new("cycle", "Sprint"))
    made(org, "Sara", new("project", "Office move"))
    assert listed(org, "Sara", f"?project={org.intranet.id}") == [
        "Y for Support",
        "Z for Intranet",
        "A private one",
        "Sprint",
    ]
    give(org.Sara, "editor", {"project": org.checks.id})
    assert "Sprint" not in listed(org, "Sara", f"?project={org.checks.id}")
    assert mine["name"]["label"] in listed(org, "Sara", f"?project={org.checks.id}")
    # A project the person cannot read, or no project at all, changes nothing.
    plain = listed(org, "Dana")
    for project in (org.intranet.id, uuid.uuid4(), "nonsense"):
        assert listed(org, "Dana", f"?project={project}") == plain


EXAMPLES = {
    "Onboarding a new employee": ("work_item", 12),
    "Monthly closing": ("work_item", 9),
    "Software release": ("cycle", 10),
    "Client project": ("project", 24),
    "Event": ("project", 30),
}


def examples_of(org, person, query=""):
    found = org.call[person]("GET", f"templates/?origin=examples{query}")
    assert found.status_code == 200, found.json()
    return {row["name"]["label"]: row for row in found.json()["results"]}


def test_creating_templates_and_browsing_examples_needs_somewhere_to_make_work(org, with_examples):
    example = examples_of(org, "Sara")["Software release"]
    for role in (None, "reader"):
        if role:
            give(org.Zaid, role, {"project": org.intranet.id})
        assert refusal(org.call["Zaid"]("POST", "templates/", new())) == (403, "cannot_create")
        assert examples_of(org, "Zaid") == {}
        assert listed(org, "Zaid", "?q=release") == []
        assert status(org, "Zaid", "GET", f"templates/{example['id']}/") == 404
        assert status(org, "Zaid", "POST", f"templates/{example['id']}/duplicate/") == 404
    with changes.automatic():
        empty = Folder.objects.create(name_en="New team")
    give(org.Zaid, "maintainer", {"folder": empty.id})
    assert examples_of(org, "Zaid")["Software release"]["id"] == example["id"]
    assert made(org, "Zaid")["mine"]


@pytest.mark.parametrize("scope", ["department", "folder"])
def test_structure_maintainers_can_offer_and_edit_templates_only_in_their_place(org, scope):
    target = place(scope, org.it.id if scope == "department" else org.support.id)
    give(org.Zaid, "maintainer", {scope: target["id"]})
    template = made(org, "Huda")
    assert shared(org, "Huda", template, places=[target]).status_code == 200
    one = f"templates/{template['id']}/"
    assert org.call["Zaid"]("GET", one).json()["draft"] == template["draft"]
    assert org.call["Zaid"]("PATCH", one, {"name": {"en": "Updated"}}).status_code == 200
    their_own = made(org, "Zaid")
    assert shared(org, "Zaid", their_own, places=[target]).status_code == 200
    if scope == "folder":
        assert shared(org, "Zaid", their_own, places=[place("department", org.it.id)]).status_code == 404


def test_the_examples_are_made_once_for_creators_in_their_language(org, with_examples):
    english = examples_of(org, "Sara")
    assert {name: (row["kind"], row["counts"]["items"]) for name, row in english.items()} == EXAMPLES
    for row in english.values():
        assert (row["example"], row["hidden"], row["owner"], row["mine"]) == (True, False, None, False)
        assert row["can"] == {"use": True, "change": False, "share": False, "delete": False, "hide": False}
        assert row["version"]["number"] == 1
    examples_of(org, "Sara")
    assert Template.objects.exclude(example_key=None).count() == TemplateVersion.objects.count() == 10
    Profile.objects.filter(user=org.Lina).update(language="ar")
    arabic = examples_of(org, "Lina")
    assert set(arabic) == {"استقبال موظف جديد", "الإقفال الشهري", "إصدار برمجي", "مشروع عميل", "فعالية"}
    onboarding = org.call["Lina"]("GET", f"templates/{arabic['استقبال موظف جديد']['id']}/").json()
    assert onboarding["payload"]["items"][0]["title"] == "استقبال {{employee}}"
    # An example is changed by nobody, not even who looks after the organization; a copy is the copier's.
    example = english["Onboarding a new employee"]
    for person in ("Sara", "Adam"):
        assert status(org, person, "PATCH", f"templates/{example['id']}/", {"name": {"en": "x"}}) == 403
        assert status(org, person, "DELETE", f"templates/{example['id']}/") == 403
    copy = org.call["Sara"]("POST", f"templates/{example['id']}/duplicate/").json()
    assert copy["can"]["change"] is True and copy["example"] is False
    assert copy["draft"]["items"][1]["title"] == "Send {{employee}} a welcome note with the plan for the first day"


def test_an_example_whose_file_changed_gets_a_new_version(org, with_examples, monkeypatch):
    examples_of(org, "Sara")
    earlier = examples.source

    def changed(name):
        found = copy.deepcopy(earlier(name))
        if name == "event":
            found["payload"]["items"][0]["title"]["en"] = "Agree on the goals of {{event_name}}"
        return found

    monkeypatch.setattr(examples, "source", changed)
    monkeypatch.setattr(examples, "_checked", False)
    event = examples_of(org, "Sara")["Event"]
    assert event["version"]["number"] == 2
    payload = org.call["Sara"]("GET", f"templates/{event['id']}/").json()["payload"]
    assert payload["items"][0]["title"] == "Agree on the goals of {{event_name}}"
    # Its Arabic edition did not change, and neither did the other examples.
    numbers = dict(Template.objects.exclude(example_key=None).values_list("example_key", "current_version__number"))
    assert numbers == {key: 2 if key == "event:en" else 1 for key in examples.KEYS}


def test_who_looks_after_the_organization_hides_an_example_from_everybody(org, with_examples):
    example = examples_of(org, "Sara")["Software release"]
    address = f"templates/{example['id']}/hidden/"
    assert refusal(org.call["Sara"]("PUT", address, {"hidden": True}))[0] == 403
    assert refusal(org.call["Adam"]("PUT", address, {"hidden": "maybe"}))[0] == 422
    assert org.call["Adam"]("PUT", f"templates/{made(org, 'Adam')['id']}/hidden/", {"hidden": True}).status_code == 404
    for _ in range(2):
        found = org.call["Adam"]("PUT", address, {"hidden": True})
        assert found.status_code == 200 and found.json()["hidden"] is True
    # Both editions are hidden; the change is recorded once.
    assert Template.objects.filter(example_key__startswith="software_release:", hidden_at=None).count() == 0
    [entry] = AuditEntry.objects.filter(action="template.example_hidden")
    assert entry.after == {"example": "software_release"}
    for person in ("Sara", "Adam"):
        assert "Software release" not in listed(org, person)
        assert status(org, person, "GET", f"templates/{example['id']}/") == 404
    assert "Software release" not in examples_of(org, "Sara")
    # Among the examples, who may show it again sees it, and cannot use it while it is hidden.
    hidden = examples_of(org, "Adam")["Software release"]
    assert hidden["hidden"] is True and hidden["can"]["hide"] is True and hidden["can"]["use"] is False
    assert examples_of(org, "Adam")["Event"]["can"]["hide"] is True
    assert org.call["Adam"]("PUT", address, {"hidden": False}).json()["hidden"] is False
    assert "Software release" in examples_of(org, "Sara")
    assert AuditEntry.objects.filter(action="template.example_shown").count() == 1


def test_the_examples_can_be_used_as_they_come(org, with_examples):
    Project.objects.filter(pk=org.intranet.id).update(cycle_view=True)
    english = examples_of(org, "Sara")
    rows = [
        {
            "start": "2027-01-03",
            "values": {
                "employee": "Maya",
                "first_day": "2027-01-19",
                "manager": str(org.Omar.id),
                "it_contact": str(org.Lina.id),
                "place": "remote",
            },
        }
    ]
    found = preview(org, english["Onboarding a new employee"], rows, detail=0)
    assert found.status_code == 200, found.json()
    [row] = found.json()["rows"]
    assert row["ok"] is True, row
    # The desk at the office is left out for someone who works remotely.
    assert row["counts"]["items"] == 11
    assert row["top"]["title"] == "Onboard Maya"
    closing = [
        {
            "start": "2027-01-03",
            "values": {"month_end": "2027-01-31", "accountant": str(org.Sara.id), "reviewer": str(org.Omar.id)},
        }
    ]
    [row] = preview(org, english["Monthly closing"], closing).json()["rows"]
    assert row["ok"] is True and row["counts"]["items"] == 9, row
    release = [
        {
            "start": "2027-01-03",
            "values": {"version": "2.4", "release_date": "2027-02-18", "release_manager": str(org.Sara.id)},
        }
    ]
    found = preview(org, english["Software release"], release, detail=0).json()
    assert found["rows"][0]["ok"] is True, found["rows"][0]
    assert found["rows"][0]["counts"] == {"items": 10, "cycles": 1, "modules": 0, "links": 9}
    assert [(cycle["start"], cycle["end"]) for cycle in found["plan"]["cycles"]] == [("2027-02-05", "2027-02-18")]


def test_a_shared_template_whose_owner_left_is_handed_over_or_deleted_unopened(org):
    kept = made(org, "Sara", new(en="Weekly report"))
    shared(org, "Sara", kept, [team(org)])
    gone = made(org, "Sara", new("cycle", "Old sprint"))
    shared(org, "Sara", gone, places=[place("project", org.intranet.id)])
    private = made(org, "Sara", new(en="Private"))
    omars = made(org, "Omar", new(en="Omar's"))
    shared(org, "Omar", omars, [team(org)])
    assert org.call["Adam"]("GET", "templates/orphans/").json()["results"] == []
    User.objects.filter(id=org.Sara.id).update(is_active=False)
    found = org.call["Adam"]("GET", "templates/orphans/").json()["results"]
    assert [
        (row["name"]["label"], row["kind"], row["owner"]["display_name"], row["audience"], row["places"])
        for row in found
    ] == [("Old sprint", "cycle", "Sara", 0, 1), ("Weekly report", "work_item", "Sara", 1, 0)]
    # Its name, its kind and how many it reaches, and nothing of what is in it.
    assert set(found[0]) == {"id", "kind", "name", "owner", "audience", "places", "uses", "last_used_at"}
    for person in ("Omar", "Lina", "Zaid"):
        assert status(org, person, "GET", "templates/orphans/") == 403
    # It stays usable by whoever it is shared with.
    assert "Weekly report" in listed(org, "Lina")
    address = f"templates/{kept['id']}/owner/"
    assert status(org, "Omar", "PUT", address, {"owner": str(org.Lina.id)}) == 403
    for wrong in (str(org.Sara.id), str(uuid.uuid4()), "nobody"):
        assert refusal(org.call["Adam"]("PUT", address, {"owner": wrong})) == (422, "invalid_owner")
    for other in (private, omars):
        assert status(org, "Adam", "PUT", f"templates/{other['id']}/owner/", {"owner": str(org.Lina.id)}) == 404
    found = org.call["Adam"]("PUT", address, {"owner": str(org.Lina.id)})
    assert found.status_code == 200 and found.json()["owner"]["display_name"] == "Lina"
    assert org.call["Lina"]("GET", f"templates/{kept['id']}/").json()["can"]["change"] is True
    [entry] = AuditEntry.objects.filter(action="template.handed_over")
    assert (entry.before, entry.after) == ({"owner": str(org.Sara.id)}, {"owner": str(org.Lina.id)})
    # Deleting needs no look inside either; a template that is no orphan stays out of reach.
    assert status(org, "Zaid", "DELETE", f"templates/{gone['id']}/") == 404
    assert org.call["Adam"]("DELETE", f"templates/{gone['id']}/").status_code == 204
    assert not Template.objects.filter(id=gone["id"]).exists()
    assert AuditEntry.objects.filter(action="template.deleted", target_id=gone["id"]).count() == 1
    for other in (private, omars):
        assert status(org, "Adam", "DELETE", f"templates/{other['id']}/") == 404
    assert org.call["Adam"]("GET", "templates/orphans/").json()["results"] == []


def test_a_team_that_has_templates_says_so(org):
    template = made(org, "Sara")
    shared(org, "Sara", template, [team(org)])
    assert [use["kind"] for use in usage.uses_of(org.networks)] == ["template"]


def onboarding(draft):
    """A work item with two sub-items, a person who is asked for and a date counted
    from the first day."""
    variables = [
        {"key": "employee", "type": "text", "name": {"en": "Employee", "ar": "الموظف"}, "required": True},
        {"key": "first_day", "type": "date", "name": {"en": "First day", "ar": "أول يوم عمل"}},
        {"key": "buddy", "type": "person", "name": {"en": "Buddy", "ar": "الزميل المرافق"}},
        {"key": "laptop", "type": "yes_no", "name": {"en": "Needs a laptop", "ar": "يحتاج إلى حاسوب"}, "default": True},
    ]
    items = [
        {"n": 1, "title": "Onboard {{employee}}", "start": "{{first_day}} - 1 week", "due": "{{first_day}} + 1 month"},
        {"n": 2, "parent": 1, "title": "Order a laptop", "due": "{{first_day}} - 5 working days"},
        {
            "n": 3,
            "parent": 1,
            "title": "Walk {{employee}} through",
            "assignees": [{"var": "buddy"}],
            "due": "{{#2.due}}",
        },
    ]
    items[1]["only_when"] = {"var": "laptop", "is": True}
    return draft | {"variables": variables, "items": items, "links": [{"from": 2, "to": 3, "type": "FS"}]}


def drafted(org, person, template, draft):
    found = org.call[person](
        "PATCH", f"templates/{template['id']}/", {"draft": draft, "draft_rev": template["draft_rev"]}
    )
    assert found.status_code == 200, found.json()
    return found.json()


def test_publishing_makes_the_draft_the_next_version(org):
    template = drafted(org, "Sara", made(org, "Sara"), onboarding(made(org, "Sara")["draft"]))
    shared(org, "Sara", template, [team(org)])
    one = f"templates/{template['id']}/"
    assert status(org, "Lina", "POST", f"{one}publish/") == 403
    assert status(org, "Zaid", "POST", f"{one}publish/") == 404
    published = org.call["Sara"]("POST", f"{one}publish/")
    assert published.status_code == 201
    assert list(published.json()) == ["version"] and published.json()["version"]["number"] == 1
    found = org.call["Sara"]("GET", one).json()
    assert found["version"]["number"] == 1 and found["has_draft"] is False and found["draft"] is None
    assert found["draft_rev"] == template["draft_rev"] + 1
    assert found["payload"] == template["draft"]
    assert found["counts"] == {"variables": 4, "items": 3, "links": 1, "cycles": 0, "modules": 0}
    # Whoever it is shared with may now use it.
    assert org.call["Lina"]("GET", one).json()["can"]["use"] is True
    # Until the draft changes again there is nothing new to publish.
    assert refusal(org.call["Sara"]("POST", f"{one}publish/")) == (409, "nothing_to_publish")
    assert TemplateVersion.objects.filter(template=template["id"]).count() == 1
    # Nothing is recorded for a template's content.
    assert not AuditEntry.objects.filter(action__startswith="template.").exclude(action="template.shared").exists()


def test_a_draft_with_problems_is_not_published_and_each_says_where_it_is(org):
    draft = onboarding(made(org, "Sara")["draft"])
    draft["items"][0]["title"] = "Onboard {{employe}}"
    draft["items"][1]["due"] = "{{#3.start}}"
    draft["items"][2]["start"] = "{{#2.due}} + 1"
    draft["items"][2]["due"] = "{{first_day}} +"
    draft["links"].append({"from": 2, "to": 9, "type": "FS"})
    template = drafted(org, "Sara", made(org, "Sara"), draft)
    found = org.call["Sara"]("POST", f"templates/{template['id']}/publish/")
    assert refusal(found) == (422, "template_has_problems")
    problems = found.json()["details"]["problems"]
    by_place = {problem["at"]: problem for problem in problems}
    assert by_place["items.0.title"]["code"] == "unknown_variable"
    assert by_place["items.0.title"]["message"] == "The variable employe is not in this template."
    assert by_place["links.1"]["message"] == "Work item 9 is not in this template."
    # A problem inside a rule says which characters it covers.
    assert {"from", "to"} <= set(by_place["items.2.due"])
    assert by_place["items.1.due"]["message"] == "Work items 2 and 3 take their dates from each other."
    assert org.call["Sara"]("GET", f"templates/{template['id']}/").json()["version"] is None


def test_an_earlier_version_can_be_restored_as_the_draft(org):
    template = made(org, "Sara")
    one = f"templates/{template['id']}/"
    first = onboarding(template["draft"])
    template = drafted(org, "Sara", template, first)
    org.call["Sara"]("POST", f"{one}publish/")
    second = first | {"items": first["items"][:1], "links": []}
    template = drafted(org, "Sara", org.call["Sara"]("GET", one).json(), second)
    org.call["Sara"]("POST", f"{one}publish/")
    shared(org, "Sara", template, [team(org)])
    versions = org.call["Sara"]("GET", f"{one}versions/").json()["results"]
    assert [(row["number"], row["current"], row["counts"]["items"]) for row in versions] == [
        (2, True, 1),
        (1, False, 3),
    ]
    assert versions[0]["published_by"] == {"id": str(org.Sara.id), "display_name": "Sara"}
    # Only who may change it may see its older versions and restore one.
    assert status(org, "Lina", "GET", f"{one}versions/") == 404
    assert status(org, "Lina", "POST", f"{one}versions/1/restore/") == 403
    assert status(org, "Zaid", "POST", f"{one}versions/1/restore/") == 404
    assert status(org, "Sara", "POST", f"{one}versions/7/restore/") == 404
    rev = org.call["Sara"]("GET", one).json()["draft_rev"]
    stale = org.call["Sara"]("POST", f"{one}versions/1/restore/", {"draft_rev": rev - 1})
    assert refusal(stale) == (409, "stale_draft")
    restored = org.call["Sara"]("POST", f"{one}versions/1/restore/", {"draft_rev": rev}).json()
    assert restored["draft"] == first and restored["draft_rev"] == rev + 1
    # The version the others use stays the last one published.
    assert restored["version"]["number"] == 2 and restored["payload"] == second
    assert org.call["Sara"]("POST", f"{one}publish/").json()["version"]["number"] == 3


def rule(org, body, person="Sara"):
    found = org.call[person]("POST", "templates/rules/check/", body)
    assert found.status_code == 200, found.json()
    return found.json()


def test_a_rule_is_checked_as_it_is_typed(org):
    variables = [{"key": "launch", "type": "date", "name": {"en": "Launch", "ar": "الإطلاق"}}]
    sample = {"today": "2026-12-17", "values": {"launch": "2027-01-31"}}
    found = rule(org, {"rule": "{{launch}} - 2 weeks", "variables": variables, "sample": sample})
    assert found == {
        "ok": True,
        "sentence": "2 weeks before Launch.",
        "canonical": "{{launch}} - 2 weeks",
        "result": "2027-01-17",
        "depends_on": [{"kind": "var", "id": "launch"}],
        "errors": [],
    }
    # Arabic digits and words are read, and the rule is stored in its one written form.
    found = rule(org, {"rule": "{{launch}} + ١ أسبوع", "variables": variables, "sample": sample})
    assert found["canonical"] == "{{launch}} + 1 week" and found["result"] == "2027-02-07"
    # Read from a work item's date, it has a result only when the sample gives that date.
    found = rule(org, {"rule": "{{#2.due}} + 1", "items": [1, 2], "cycles": [{"n": 1, "name": "Sprint"}]})
    assert found["ok"] is True and found["result"] is None and found["depends_on"] == [{"kind": "item", "id": "2.due"}]
    found = rule(org, {"rule": "{{#2.due}} + 1", "items": [2], "sample": {"dates": {"#2.due": "2027-01-04"}}})
    assert found["result"] == "2027-01-05"


@pytest.mark.feature("templates")
@pytest.mark.parametrize(
    ("source", "expected"),
    [("WORKDAY(START, 2)", "2027-01-12"), ("WEEKSTART(START)", "2027-01-04")],
)
def test_date_rule_samples_follow_the_organization_calendar(org, working_monday_to_friday, source, expected):
    sample = {"start": str(working_monday_to_friday)}
    found = rule(org, {"rule": source, "sample": sample})
    assert found["ok"] is True and found["result"] == expected


def test_a_wrong_rule_says_where_and_why(org):
    found = rule(org, {"rule": "{{nope}} + 1 week"})
    assert found["ok"] is False and found["sentence"] is None and found["result"] is None
    assert [set(error) for error in found["errors"]] == [{"from", "to", "code", "message"}]
    assert found["errors"][0]["from"] == 0
    # A field's rule may give a number; a date rule may not.
    number = [{"key": "budget", "type": "number"}]
    assert rule(org, {"rule": "{{budget}} * 2", "variables": number})["ok"] is False
    found = rule(
        org, {"rule": "{{budget}} * 2", "variables": number, "wants": "any", "sample": {"values": {"budget": 5}}}
    )
    assert found["ok"] is True and found["result"] == "10"
    bad = org.call["Sara"]("POST", "templates/rules/check/", {"variables": [{"key": "Bad Key", "type": "date"}]})
    assert bad.status_code == 422


def published(org, person="Sara", change=None):
    """The onboarding example, published by Sara and shared with the team Networks."""
    template = made(org, person)
    draft = onboarding(template["draft"])
    if change:
        change(draft)
    template = drafted(org, person, template, draft)
    assert org.call[person]("POST", f"templates/{template['id']}/publish/").status_code == 201
    shared(org, person, template, [team(org)])
    return template


def preview(org, template, rows, person="Sara", project=None, **more):
    body = {"target": {"project": str((project or org.intranet).id)}, "rows": rows, **more}
    return org.call[person]("POST", f"templates/{template['id']}/preview/", body)


def maya(org, **values):
    return {
        "start": "2027-01-04",
        "values": {"employee": "Maya", "first_day": "2027-01-19", "buddy": str(org.Lina.id)} | values,
    }


def test_a_preview_shows_what_would_be_made_and_makes_nothing(org):
    template = published(org)
    found = preview(org, template, [maya(org)], detail=0)
    assert found.status_code == 200, found.json()
    row = found.json()["rows"][0]
    assert row["ok"] is True and row["problems"] == [] and row["left_out"] == []
    assert row["counts"] == {"items": 3, "cycles": 0, "modules": 0, "links": 1}
    assert row["top"] == {"kind": "work_item", "title": "Onboard Maya", "start": "2027-01-12", "due": "2027-02-19"}
    plan = found.json()["plan"]
    items = {item["n"]: item for item in plan["items"]}
    assert [items[n]["parent"] for n in (1, 2, 3)] == [None, 1, 1]
    assert items[3]["title"] == "Walk Maya through"
    assert items[3]["assignees"] == [{"id": str(org.Lina.id), "display_name": "Lina"}]
    # Five working days before Tuesday 19 January, the weekend being Friday and Saturday.
    assert items[2]["due"] == items[3]["due"] == "2027-01-12"
    assert plan["links"] == [{"from": 2, "to": 3, "type": "FS", "lag_days": 0}]
    assert not Issue.objects.filter(project=org.intranet).exists()
    # Without the detail, only each row's summary comes back.
    assert preview(org, template, [maya(org)]).json()["plan"] is None


def test_an_item_whose_condition_is_not_met_is_left_out_with_its_links(org):
    template = published(org)
    found = preview(org, template, [maya(org, laptop=False)], detail=0).json()
    assert found["rows"][0]["counts"] == {"items": 2, "cycles": 0, "modules": 0, "links": 0}
    # A date read from the skipped work item is still worked out.
    assert [item["due"] for item in found["plan"]["items"]] == ["2027-02-19", "2027-01-12"]


def test_each_row_says_what_is_wrong_with_its_answers(org):
    template = published(org)
    rows = [
        maya(org),
        {"values": {"first_day": "next week", "buddy": str(org.Zaid.id)}},
        {"values": {"employee": "Sami", "buddy": str(uuid.uuid4())}},
    ]
    found = preview(org, template, rows)
    assert found.status_code == 200, found.json()
    first, second, third = found.json()["rows"]
    assert first["ok"] is True
    assert second["ok"] is False
    assert {(problem["at"], problem["code"]) for problem in second["problems"]} == {
        ("var:employee", "needs_answer"),
        ("var:first_day", "wrong_answer"),
        ("var:buddy", "not_assignable"),
    }
    messages = {problem["code"]: problem["message"] for problem in second["problems"]}
    assert messages["needs_answer"] == "Employee needs an answer."
    assert {(problem["at"], problem["code"]) for problem in third["problems"]} == {("var:buddy", "wrong_answer")}


def test_typed_cells_are_read_as_people_type_them(org):
    template = published(org)
    values = {"employee": "Maya", "first_day": "19/1/2027", "buddy": "lina@example.com", "laptop": "no"}
    found = preview(org, template, [{"values": values}], cells="text", detail=0).json()
    assert found["rows"][0]["ok"] is True, found["rows"][0]
    assert found["rows"][0]["counts"]["items"] == 2
    assert found["plan"]["items"][1]["assignees"] == [{"id": str(org.Lina.id), "display_name": "Lina"}]
    wrong = preview(org, template, [{"values": values | {"buddy": "Nobody"}}], cells="text").json()
    assert [problem["code"] for problem in wrong["rows"][0]["problems"]] == ["wrong_answer"]


def test_pasted_start_days_and_people_are_checked_per_row_and_again_on_create(org):
    template = published(org)
    rows = [maya(org) | {"start": "١٩ يناير ٢٠٢٧"}, maya(org) | {"start": "31/02/2027"}]
    shown = preview(org, template, rows, cells="text").json()["rows"]
    assert shown[0]["ok"] is True
    assert [(p["at"], p["code"]) for p in shown[1]["problems"]] == [("start", "wrong_answer")]
    assert refusal(used(org, template, rows, cells="text")) == (422, "rows_have_problems")
    assert not TemplateRun.objects.exists()
    made = used(org, template, rows[:1], key="corrected", cells="text").json()
    assert made["instances"][0]["start"] == "2027-01-19"


def test_the_texts_are_in_the_language_of_whoever_uses_it(org):
    template = published(org, change=lambda draft: draft["items"][0].update(title="{{employee}} from {{first_day}}"))
    Profile.objects.filter(user=org.Lina).update(language="ar")
    org.Lina.refresh_from_db()
    found = preview(org, template, [maya(org)], person="Lina")
    assert found.json()["rows"][0]["top"]["title"] == "Maya from 19 يناير 2027"


def test_a_blocked_item_and_unavailable_team_do_not_disappear_from_the_preview(org):
    def change(draft):
        draft["items"][0].update(state={"group": "blocked"}, team={"name": "Budget review"})

    template = published(org, change=change)
    State.objects.create(project=org.intranet, name="Backlog", group="backlog", default=True)
    doing = State.objects.create(project=org.intranet, name="Doing", group="started")
    found = preview(org, template, [maya(org)], detail=0).json()
    assert found["plan"]["items"][0]["state"]["id"] == str(doing.id)
    assert {one["at"]: one["what"] for one in found["rows"][0]["left_out"]} == {
        "item:1.state": "blocked",
        "item:1.team": "Budget review",
    }
    assert not Issue.objects.filter(project=org.intranet).exists()


def test_what_the_project_lacks_is_left_out_and_said(org):
    def change(draft):
        draft["items"][0]["state"] = {"name": "Waiting", "group": "backlog"}
        draft["items"][0]["labels"] = [{"name": "Hiring"}, {"name": "People"}]
        draft["items"][0]["estimate"] = {"value": "5"}
        draft["items"][0]["assignees"] = [{"user": str(org.Zaid.id)}]

    template = published(org, change=change)
    with transaction.atomic():
        backlog = State.objects.create(project=org.intranet, name="Backlog", group="backlog", default=True)
        Label.objects.create(project=org.intranet, name="hiring")
    found = preview(org, template, [maya(org)], detail=0).json()
    row = found["rows"][0]
    assert row["ok"] is True
    assert sorted((one["at"], one["what"]) for one in row["left_out"]) == [
        ("item:1.assignees", "Zaid"),
        ("item:1.estimate", "5"),
        ("item:1.labels", "People"),
        ("item:1.state", "Waiting"),
    ]
    assert {one["at"]: one["why"] for one in row["left_out"]}["item:1.state"] == (
        "This project has no such status, so Backlog is used."
    )
    first = found["plan"]["items"][0]
    assert first["state"] == {"id": str(backlog.id), "name": "Backlog", "group": "backlog"}
    assert [label["name"] for label in first["labels"]] == ["hiring"]
    assert first["assignees"] == []
    # Whoever manages the project may have the missing labels made.
    give(org.Omar, "editor", {"project": org.intranet.id})
    shared(org, "Sara", template, [team(org), {"kind": "person", "id": str(org.Omar.id)}])
    found = preview(org, template, [maya(org)], person="Omar", create_labels=True, detail=0).json()
    labels = found["plan"]["items"][0]["labels"]
    assert [(label["name"], label["create"]) for label in labels] == [("hiring", False), ("People", True)]


def test_who_may_preview_and_with_which_version(org):
    template = published(org)
    one = f"templates/{template['id']}/preview/"
    rows = [maya(org)]
    # Not shared with Zaid, the template is not there for him.
    assert status(org, "Zaid", "POST", one, {"target": {"project": str(org.intranet.id)}, "rows": rows}) == 404
    # Lina reads it through her team, but not a project she cannot read.
    assert preview(org, template, rows, person="Lina").status_code == 200
    assert preview(org, template, rows, person="Lina", project=org.checks).status_code == 404
    # Reading a project is not enough to add work items to it.
    give(org.Lina, [PROJECT_READ], {"project": org.checks.id})
    refused = preview(org, template, rows, person="Lina", project=org.checks)
    assert refusal(refused) == (403, "cannot_create_here")
    assert refused.json()["message"] == "You cannot add work items to Daily checks."
    # The draft and older versions are for whoever may change the template.
    assert preview(org, template, rows, person="Lina", version="draft").status_code == 404
    assert preview(org, template, rows, person="Lina", version=1).status_code == 200
    assert preview(org, template, rows, version="draft").status_code == 404
    current = org.call["Sara"]("GET", f"templates/{template['id']}/").json()
    drafted(org, "Sara", current, current["payload"] | {"links": []})
    draft = preview(org, template, rows, version="draft").json()
    assert draft["rows"][0]["counts"]["links"] == 0
    assert preview(org, template, rows, person="Lina", version="draft").status_code == 404


def test_an_unpublished_template_and_too_many_rows_are_refused(org):
    template = made(org, "Sara")
    rows = [maya(org)]
    assert refusal(preview(org, template, rows)) == (409, "not_published")
    template = published(org)
    found = preview(org, template, [maya(org)] * 101)
    assert refusal(found) == (422, "too_many_rows")
    assert found.json()["details"] == {"most": 100}
    assert refusal(preview(org, template, [])) == (422, "invalid_template")
    assert refusal(org.call["Sara"]("POST", f"templates/{template['id']}/preview/", {"rows": rows})) == (
        422,
        "invalid_template",
    )


def test_a_project_template_plans_the_new_project_and_who_joins_it(org):
    template = made(org, "Huda", new("project", "Office move"))
    draft = template["draft"] | {
        "variables": [{"key": "owner", "type": "person", "name": {"en": "Owner"}}],
        "project": {"name": "Move {{owner}}", "lead": {"var": "owner"}},
        "items": [{"n": 1, "title": "Pack", "start": "START", "due": "START + 2 weeks"}],
    }
    template = drafted(org, "Huda", template, draft)
    assert org.call["Huda"]("POST", f"templates/{template['id']}/publish/").status_code == 201
    body = {
        "target": {"folder": str(org.support.id)},
        "rows": [
            {"start": "2027-03-01", "values": {"owner": str(org.Omar.id)}, "project": {"identifier": "move"}},
            {"start": "2027-03-01", "values": {"owner": str(org.Omar.id)}, "project": {"identifier": "intra"}},
            {"start": "2027-03-01", "values": {}, "project": {"name": " "}},
        ],
        "detail": 0,
    }
    found = org.call["Huda"]("POST", f"templates/{template['id']}/preview/", body)
    assert found.status_code == 200, found.json()
    first, second, third = found.json()["rows"]
    assert first["ok"] is True
    assert first["top"] == {"kind": "project", "title": "Move Omar", "start": "2027-03-01", "due": "2027-03-15"}
    plan = found.json()["plan"]
    assert plan["project"]["identifier"] == "MOVE" and plan["project"]["lead"] == str(org.Omar.id)
    assert plan["adds_members"] == [{"id": str(org.Omar.id), "display_name": "Omar"}]
    # INTRA is Intranet's code, and two rows of one run cannot make two projects of one name.
    assert [(problem["at"], problem["code"]) for problem in second["problems"]] == [
        ("project.identifier", "code_taken"),
        ("project.name", "name_taken"),
    ]
    # With nothing typed, the name is the template's, filled in with what there is.
    assert [problem["code"] for problem in third["problems"]] == ["needs_project_code"]
    # Only who may add a project there may use it there.
    shared(org, "Huda", template, [{"kind": "person", "id": str(org.Sara.id)}])
    assert refusal(org.call["Sara"]("POST", f"templates/{template['id']}/preview/", body)) == (
        403,
        "cannot_create_here",
    )


def used(org, template, rows, person="Sara", key="first", project=None, **more):
    body = {"target": {"project": str((project or org.intranet).id)}, "rows": rows, **more}
    return org.call[person]("POST", f"templates/{template['id']}/runs/", body, **{"Idempotency-Key": key})


@pytest.mark.feature("templates")
@pytest.mark.parametrize("copies", [1, 2], ids=["immediate", "queued"])
def test_template_preview_and_run_follow_the_organization_calendar(org, working_monday_to_friday, copies, monkeypatch):
    template = made(org, "Sara")
    item = {"n": 1, "title": "Prepare handoff", "start": "WEEKSTART(START)", "due": "WORKDAY(START, 2)"}
    # Schedule by duration generates these two rules. Review follows Friday's delivery and a Monday holiday.
    delivery = {
        "n": 2,
        "parent": 1,
        "title": "Deliver",
        "start": 'ONWORKDAY(START, "next")',
        "due": "{{#2.start}} + 1 working day",
    }
    review = {"n": 3, "parent": 1, "title": "Review", "start": "{{#2.due}} + 1 working day", "due": "{{#3.start}}"}
    links = [{"from": 2, "to": 3, "type": "FS"}]
    template = drafted(org, "Sara", template, template["draft"] | {"items": [item, delivery, review], "links": links})
    assert org.call["Sara"]("POST", f"templates/{template['id']}/publish/").status_code == 201
    row = {"start": str(working_monday_to_friday)}
    reads = Mock(wraps=calendar.working_week)
    monkeypatch.setattr(calendar, "working_week", reads)
    planned = preview(org, template, [row], detail=0)
    assert planned.status_code == 200, planned.json()
    [shown] = planned.json()["rows"]
    assert shown["ok"] is True, shown
    assert (shown["top"]["start"], shown["top"]["due"]) == ("2027-01-04", "2027-01-12")
    tasks = {task["n"]: task for task in planned.json()["plan"]["items"]}
    assert (tasks[2]["start"], tasks[2]["due"], tasks[3]["start"]) == ("2027-01-07", "2027-01-08", "2027-01-12")
    reads.assert_called_once_with()

    reads.reset_mock()
    found = used(org, template, [row] * copies)
    assert found.status_code == (201 if copies == 1 else 202), found.json()
    reads.assert_called_once_with()
    if copies == 2:
        reads.reset_mock()
        assert runs.execute(found.json()["id"]) is True
        reads.assert_called_once_with()
    made_items = Issue.issue_objects.filter(project=org.intranet, name=item["title"])
    assert list(made_items.values_list("start_date", "target_date")) == [(date(2027, 1, 4), date(2027, 1, 12))] * copies
    blockers = IssueRelation.objects.filter(project=org.intranet, relation_type="blocked_by")
    actual = blockers.values_list(
        "issue__name", "issue__start_date", "related_issue__name", "related_issue__target_date"
    )
    assert list(actual) == [("Review", date(2027, 1, 12), "Deliver", date(2027, 1, 8))] * copies


@pytest.mark.feature("templates")
def test_template_assigns_only_a_unique_team_that_can_work_in_the_destination(org):
    from projectzero.items.team_work_models import TeamWork

    template = published(org, change=lambda draft: draft["items"][0].update(team={"name": "Networks"}))
    unavailable = preview(org, template, [maya(org)], detail=0).json()
    assert unavailable["rows"][0]["left_out"][0]["at"] == "item:1.team"
    give([team(org)], "editor", {"folder": org.support.id})
    available = preview(org, template, [maya(org)], detail=0).json()
    assert available["plan"]["items"][0]["team"]["id"] == str(org.networks.id)
    assert available["rows"][0]["left_out"] == []
    assert used(org, template, [maya(org)]).json()["state"] == "done"
    assert TeamWork.objects.get().team == org.networks
    with changes.change(org.Adam) as ch:
        other = teams.create(ch, name_en="Networks", department=org.it)
    give([{"kind": "team", "id": other.id}], "editor", {"project": org.intranet.id})
    ambiguous = preview(org, template, [maya(org)], detail=0).json()
    assert ambiguous["rows"][0]["left_out"][0]["at"] == "item:1.team"


@pytest.mark.feature("workload")
def test_a_template_carries_the_time_estimate(org):
    template = published(org, change=lambda draft: draft["items"][0].update(effort=240))
    assert used(org, template, [maya(org)]).json()["state"] == "done"
    assert Effort.objects.get().minutes == 240


def test_custom_field_bindings_agree_in_preview_and_created_items(org):
    def field(kind):
        return Field.objects.create(scope_type="project", project=org.intranet, type=kind, name_en=kind)

    title, option, day, cost = (field(kind) for kind in ("text", "dropdown", "date", "money"))
    cost.config = {"currency": "SAR"}
    cost.save()
    high = FieldOption.objects.create(field=option, name_ar="عاجل")

    def change(draft):
        draft["variables"].extend(
            [
                {"key": "amount", "type": "money", "currency": "SAR", "name": {"en": "Amount"}},
                {
                    "key": "tier",
                    "type": "choice",
                    "name": {"en": "Tier"},
                    "options": [{"key": "urgent", "name": {"en": "Urgent", "ar": "عاجل"}}],
                },
            ]
        )
        draft["items"][0]["fields"] = {
            str(title.id): {"value": "On site"},
            str(option.id): {"var": "tier"},
            str(day.id): {"rule": "START + 3"},
            str(cost.id): {"rule": "{{amount}} * 0.1"},
        }

    template = published(org, change=change)
    rows = [maya(org, amount="120.00", tier="urgent")]
    previewed = preview(org, template, rows, detail=0).json()
    assert previewed["rows"][0]["ok"], previewed["rows"][0]
    fields = previewed["plan"]["items"][0]["fields"]
    assert fields[str(title.id)] == "On site"
    assert fields[str(option.id)] == str(high.id)
    assert fields[str(day.id)] == "2027-01-07"
    assert float(fields[str(cost.id)]) == 12
    run = used(org, template, rows).json()
    assert run["state"] == "done", run
    issue = Issue.issue_objects.get(project=org.intranet, name="Onboard Maya")
    stored = values.read([issue.id])[issue.id]
    assert stored[str(title.id)] == "On site" and stored[str(option.id)] == str(high.id)
    assert float(stored[str(cost.id)]) == 12


def test_required_and_hidden_fields_never_turn_into_silent_writes(org):
    restricted = Field.objects.create(scope_type="project", project=org.intranet, type="text", name_en="Private code")
    FieldRole.objects.create(field=restricted, role=roles.builtin("manager"), can_view=True)
    required = Field.objects.create(
        scope_type="project", project=org.intranet, type="text", required=True, name_en="Area"
    )

    def change(draft):
        draft["items"][0]["fields"] = {str(restricted.id): {"value": "private-marker"}}

    template = published(org, change=change)
    found = preview(org, template, [maya(org)], detail=0).json()
    assert "Private code" not in str(found) and "private-marker" not in str(found)
    assert found["rows"][0]["left_out"] and not found["rows"][0]["ok"]
    assert {p["code"] for p in found["rows"][0]["problems"]} == {"field_required"}
    assert used(org, template, [maya(org)]).status_code == 422
    assert not TemplateRun.objects.exists()
    required.required = False
    required.save()
    assert used(org, template, [maya(org)]).json()["state"] == "done"
    issue = Issue.issue_objects.get(project=org.intranet, name="Onboard Maya")
    assert str(restricted.id) not in values.read([issue.id])[issue.id]


def test_using_a_template_makes_its_work_items_once(org):
    template = published(org)
    found = used(org, template, [maya(org)])
    assert found.status_code == 201, found.json()
    run = found.json()
    assert (run["state"], run["total"], run["done"], run["failed"], run["can_undo"]) == ("done", 1, 1, 0, True)
    assert run["item_count"] == 3
    assert run["project"] == {"id": str(org.intranet.id), "name": org.intranet.name}
    assert run["template"] == {"id": template["id"], "label": "Onboarding"} and run["version"] == 1
    [row] = run["instances"]
    assert row["state"] == "done" and row["error"] is None and row["label"] == "Onboard Maya"
    top = Issue.issue_objects.get(id=row["root"]["id"])
    assert row["root"] == {
        "kind": "work_item",
        "id": str(top.id),
        "ref": f"INTRA-{top.sequence_id}",
        "name": "Onboard Maya",
        "project_id": str(org.intranet.id),
    }
    items = {issue.name: issue for issue in Issue.issue_objects.filter(project=org.intranet)}
    assert set(items) == {"Onboard Maya", "Order a laptop", "Walk Maya through"}
    laptop, walk = items["Order a laptop"], items["Walk Maya through"]
    assert laptop.parent_id == walk.parent_id == top.id
    assert (str(top.start_date), str(top.target_date), str(laptop.target_date)) == (
        "2027-01-12",
        "2027-02-19",
        "2027-01-12",
    )
    assert list(IssueAssignee.objects.filter(issue=walk).values_list("assignee_id", flat=True)) == [org.Lina.id]
    assert top.created_by_id == org.Sara.id
    # Finish-to-start: the walk-through is blocked by the laptop.
    relation = IssueRelation.objects.get(project=org.intranet)
    assert (relation.issue_id, relation.related_issue_id, relation.relation_type) == (walk.id, laptop.id, "blocked_by")
    trace = MadeFrom.objects.filter(issue__in=items.values())
    assert trace.count() == 3 and trace.get(top=True).issue_id == top.id
    assert {(one.template_id, one.version_number, one.made_by_id) for one in trace} == {
        (uuid.UUID(template["id"]), 1, org.Sara.id)
    }
    # The same key again answers with the same run and makes nothing more.
    again = used(org, template, [maya(org, employee="Sami")])
    assert again.status_code == 201 and again.json()["id"] == run["id"]
    assert Issue.issue_objects.filter(project=org.intranet).count() == 3
    entry = AuditEntry.objects.get(action="template.run")
    assert entry.after == {"version": 1, "project_id": str(org.intranet.id), "count": 1}
    assert Template.objects.get(id=template["id"]).uses == 1
    # A run is its creator's alone.
    assert [one["id"] for one in org.call["Sara"]("GET", "template-runs/").json()["results"]] == [run["id"]]
    assert org.call["Sara"]("GET", f"template-runs/{run['id']}/").json() == run
    assert org.call["Lina"]("GET", "template-runs/").json()["results"] == []
    assert status(org, "Lina", "GET", f"template-runs/{run['id']}/") == 404


def test_rows_with_problems_make_nothing(org):
    template = published(org)
    found = used(org, template, [maya(org), {"values": {"first_day": "soon"}}])
    assert refusal(found) == (422, "rows_have_problems")
    [row] = found.json()["details"]["rows"]
    assert row["position"] == 1
    assert {problem["code"] for problem in row["problems"]} == {"needs_answer", "wrong_answer"}
    assert not TemplateRun.objects.exists() and not Issue.issue_objects.filter(project=org.intranet).exists()
    # Only a published version is made, never the draft.
    assert refusal(used(org, template, [maya(org)], key="draft", version="draft")) == (422, "invalid_template")


def test_a_worker_cannot_finalize_a_run_while_another_still_owns_queued_rows(org):
    run = used(org, published(org), [maya(org), maya(org, employee="Sami")]).json()
    row = TemplateRun.objects.get(id=run["id"])
    runs._finish(row, by_job=True)
    row.refresh_from_db()
    assert row.finished_at is None and row.payload and row.state == "queued"
    assert runs.execute(row.id)
    row.refresh_from_db()
    assert row.state == "done" and row.done == 2 and row.finished_at


def test_many_rows_are_made_by_a_job_and_a_row_that_fails_fails_alone(org):
    template = published(org)
    dana = give(org.Dana, "editor", {"project": org.intranet.id})
    rows = [maya(org, buddy=str(org.Dana.id)), maya(org, employee="Sami")]
    found = used(org, template, rows)
    assert found.status_code == 202, found.json()
    run = found.json()
    assert run["state"] == "queued" and [row["state"] for row in run["instances"]] == ["queued", "queued"]
    assert Job.objects.filter(kind="templates.run", payload={"run_id": run["id"]}, private=True).exists()
    # Dana leaves the project before the job makes the rows.
    take(dana)
    assert runs.execute(run["id"]) is True
    run = org.call["Sara"]("GET", f"template-runs/{run['id']}/").json()
    assert (run["state"], run["done"], run["failed"]) == ("partly", 1, 1)
    first, second = run["instances"]
    assert first["state"] == "failed" and first["root"] is None
    assert (first["error"]["code"], first["error"]["at"]) == ("not_assignable", "var:buddy")
    assert first["error"]["message"].startswith("The person chosen for Buddy is not a member of this project")
    assert second["state"] == "done" and second["root"]["name"] == "Onboard Sami"
    assert set(Issue.issue_objects.filter(project=org.intranet).values_list("name", flat=True)) == {
        "Onboard Sami",
        "Order a laptop",
        "Walk Sami through",
    }


def test_two_runs_of_one_person_at_a_time(org):
    template = published(org)
    rows = [maya(org), maya(org)]
    assert used(org, template, rows, key="one").status_code == 202
    assert used(org, template, rows, key="two").status_code == 202
    assert refusal(used(org, template, rows, key="three")) == (409, "run_in_progress")
    # Somebody else may still use it.
    assert used(org, template, [maya(org)], person="Lina", key="one").status_code == 201


def test_a_cycle_template_makes_its_cycle_with_its_work_items_in_it(org):
    template = made(org, "Omar", new("cycle", "Sprint"))
    draft = template["draft"] | {
        "variables": [{"key": "goal", "type": "text", "name": {"en": "Goal"}}],
        "cycles": [{"n": 1, "name": "Sprint: {{goal}}", "start": "START", "end": "START + 13"}],
        "items": [
            {"n": 1, "title": "Plan {{goal}}", "cycle": 1, "due": "{{cycle1.start}} + 1", "labels": [{"name": "Plan"}]}
        ],
    }
    template = drafted(org, "Omar", template, draft)
    assert org.call["Omar"]("POST", f"templates/{template['id']}/publish/").status_code == 201
    rows = [{"start": "2027-01-03", "values": {"goal": "Search"}}]
    disabled = preview(org, template, rows, person="Omar").json()["rows"][0]
    assert disabled["problems"] == [
        {"at": "cycle:1.start", "code": "cycles_off", "message": "Cycles are switched off in Intranet."}
    ]
    assert refusal(used(org, template, rows, person="Omar", key="disabled")) == (422, "rows_have_problems")
    assert not Cycle.objects.exists()
    give(org.Omar, "editor", {"project": org.checks.id})
    blocked = preview(org, template, rows, person="Omar", project=org.checks).json()["rows"][0]
    assert blocked["problems"][0]["code"] == "no_cycles_in_a_list"
    Project.objects.filter(pk=org.intranet.id).update(cycle_view=True)
    overlapping = rows + [{"start": "2027-01-16", "values": {"goal": "Second"}}]
    before = preview(org, template, overlapping, person="Omar").json()["rows"]
    assert before[0]["ok"] is True and before[1]["problems"][0]["code"] == "cycle_overlaps"
    conflict = used(org, template, overlapping, person="Omar")
    assert refusal(conflict) == (422, "rows_have_problems")
    assert not TemplateRun.objects.exists()
    found = used(org, template, rows, person="Omar", create_labels=True)
    assert found.status_code == 201, found.json()
    [row] = found.json()["instances"]
    assert row["state"] == "done", row
    cycle = Cycle.objects.get(project=org.intranet)
    assert row["root"] == {
        "kind": "cycle",
        "id": str(cycle.id),
        "ref": None,
        "name": "Sprint: Search",
        "project_id": str(org.intranet.id),
    }
    assert (cycle.start_date.date().isoformat(), cycle.end_date.date().isoformat()) == ("2027-01-03", "2027-01-16")
    item = Issue.issue_objects.get(project=org.intranet)
    assert item.name == "Plan Search" and str(item.target_date) == "2027-01-04"
    assert CycleIssue.objects.filter(cycle=cycle, issue=item).exists()
    assert list(Label.objects.filter(project=org.intranet).values_list("name", flat=True)) == ["Plan"]
    assert MadeFrom.objects.get(cycle=cycle).top is True
    # A second sprint over the same days is a problem of its row.
    again = used(org, template, rows, person="Omar", key="again")
    assert refusal(again) == (422, "rows_have_problems")
    assert again.json()["details"]["rows"][0]["problems"][0]["code"] == "cycle_overlaps"


def made_by_a_job(org, rows, meanwhile=None):
    run = used(org, published(org), rows).json()
    if meanwhile:
        meanwhile()
    assert runs.execute(run["id"]) is True
    return run["id"]


def test_taking_a_run_back_deletes_what_nobody_changed_since(org):
    run_id = made_by_a_job(org, [maya(org), maya(org, employee="Sami")])
    sami = Issue.issue_objects.get(project=org.intranet, name="Onboard Sami")
    IssueComment.objects.create(
        issue=sami, project=org.intranet, workspace=org.intranet.workspace, actor=org.Lina, comment_html="<p>Hi</p>"
    )
    assert status(org, "Lina", "POST", f"template-runs/{run_id}/undo/") == 404
    found = org.call["Sara"]("POST", f"template-runs/{run_id}/undo/")
    assert found.status_code == 200, found.json()
    run = found.json()
    assert (run["state"], run["can_undo"]) == ("done", False)
    first, second = run["instances"]
    assert (first["state"], first["root"], first["kept"]) == ("undone", None, None)
    assert second["state"] == "kept" and second["root"]["name"] == "Onboard Sami"
    assert second["kept"] == {
        "ref": f"INTRA-{sami.sequence_id}",
        "by": {"id": str(org.Lina.id), "display_name": org.Lina.display_name},
    }
    # Maya's work items are deleted as a person's delete does it; Sami's row is left whole.
    assert set(Issue.issue_objects.filter(project=org.intranet).values_list("name", flat=True)) == {
        "Onboard Sami",
        "Order a laptop",
        "Walk Sami through",
    }
    gone = Issue.all_objects.filter(project=org.intranet, name="Onboard Maya").get()
    assert gone.deleted_at is not None and not MadeFrom.objects.filter(issue=gone).exists()
    assert MadeFrom.objects.filter(issue=sami).exists()
    entry = AuditEntry.objects.get(action="template.run_undone")
    assert entry.after == {"undone": 1, "kept": 1}
    # Repeating the same command after a lost response is harmless.
    assert org.call["Sara"]("POST", f"template-runs/{run_id}/undo/").json() == run
    assert AuditEntry.objects.filter(action="template.run_undone").count() == 1


def test_the_history_that_plane_writes_later_does_not_keep_a_run(org, plane_writes_history):
    with plane_writes_history():
        run_id = made_by_a_job(org, [maya(org), maya(org, employee="Sami")])
    made = Issue.issue_objects.filter(project=org.intranet)
    assert IssueActivity.objects.filter(issue__in=made, verb="created").count() == made.count() == 6
    made.filter(name="Onboard Sami").update(priority="urgent", updated_by=org.Lina)
    run = org.call["Sara"]("POST", f"template-runs/{run_id}/undo/").json()
    assert [row["state"] for row in run["instances"]] == ["undone", "kept"]
    assert run["instances"][1]["kept"]["by"]["id"] == str(org.Lina.id)


@pytest.mark.parametrize("activity", ["reaction", "timer", "update", "relation", "field"])
def test_undo_keeps_an_entire_row_with_new_work_even_before_history_arrives(org, activity):
    run_id = made_by_a_job(org, [maya(org), maya(org, employee="Sami")])
    item = Issue.issue_objects.get(project=org.intranet, name="Onboard Sami")
    if activity == "reaction":
        IssueReaction.objects.create(project=org.intranet, actor=org.Lina, issue=item, reaction="ok")
    elif activity == "timer":
        TimeEntry.objects.create(issue=item, user=org.Lina, started_at=timezone.now(), entry_date=date.today())
    elif activity == "relation":
        other = Issue.objects.create(project=org.intranet, name="Next project")
        IssueRelation.objects.create(project=org.intranet, issue=other, related_issue=item, relation_type="relates_to")
    elif activity == "field":
        other = Issue.objects.create(project=org.intranet, name="Next project")
        field = Field.objects.create(scope_type="project", project=org.intranet, type="relation", name_en="Goes with")
        Value.objects.create(field=field, issue=other, value_item=item)
    else:
        Issue.objects.filter(id=item.id).update(name="Revised", updated_by=org.Lina, updated_at=timezone.now())
    answer = org.call["Sara"]("POST", f"template-runs/{run_id}/undo/").json()
    first, second = answer["instances"]
    assert (first["state"], second["state"]) == ("undone", "kept")
    assert Issue.issue_objects.filter(parent=item).count() == 2
    if activity == "field":
        assert second["kept"]["by"] is None
    if activity == "timer":
        assert second["kept"]["by"] is None and TimeEntry.objects.filter(issue=item).exists()


def test_a_run_is_taken_back_within_a_day(org):
    run_id = made_by_a_job(org, [maya(org), maya(org, employee="Sami")])
    TemplateRun.objects.filter(id=run_id).update(undo_until=timezone.now())
    assert org.call["Sara"]("GET", f"template-runs/{run_id}/").json()["can_undo"] is False
    assert refusal(org.call["Sara"]("POST", f"template-runs/{run_id}/undo/")) == (409, "undo_closed")
    assert Issue.issue_objects.filter(project=org.intranet).count() == 6


def test_a_row_that_failed_is_made_again_with_its_answers_corrected(org):
    dana = give(org.Dana, "editor", {"project": org.intranet.id})
    rows = [maya(org, buddy=str(org.Dana.id)), maya(org, employee="Sami")]
    run_id = made_by_a_job(org, rows, meanwhile=lambda: take(dana))
    run = org.call["Sara"]("GET", f"template-runs/{run_id}/").json()
    assert run["state"] == "partly" and run["instances"][0]["values"]["buddy"] == str(org.Dana.id)
    assert run["instances"][0]["start"] == "2027-01-04"

    def retried(rows, person="Sara"):
        return org.call[person]("POST", f"template-runs/{run_id}/retry/", {"rows": rows})

    assert status(org, "Lina", "POST", f"template-runs/{run_id}/retry/", {"rows": [{"position": 0}]}) == 404
    # Only a row that failed is made again.
    assert refusal(retried([{"position": 1, "values": maya(org)["values"]}])) == (422, "invalid_template")
    wrong = retried([{"position": 0, "values": maya(org, first_day="soon")["values"]}])
    assert refusal(wrong) == (422, "rows_have_problems")
    assert wrong.json()["details"]["rows"][0]["position"] == 0
    found = retried([{"position": 0, "values": maya(org)["values"]}])
    assert found.status_code == 200, found.json()
    run = found.json()
    assert (run["state"], run["done"], run["failed"], run["can_undo"]) == ("done", 2, 0, True)
    first = run["instances"][0]
    assert first["state"] == "done" and first["error"] is None and first["root"]["name"] == "Onboard Maya"
    assert first["values"]["buddy"] == str(org.Lina.id)
    assert Issue.issue_objects.filter(project=org.intranet).count() == 6
    # Lina hears of each row that gave her work once, when it was made.
    told = Notification.objects.filter(receiver=org.Lina, data__pz__kind="template.assigned")
    assert [notice.data["pz"]["text"] for notice in told] == ["They used a template. Work items given to you: 1."] * 2
    assert refusal(retried([{"position": 0, "values": maya(org)["values"]}])) == (409, "nothing_to_retry")


def test_whoever_was_given_work_hears_of_it_and_the_creator_of_a_job_when_it_ends(org):
    run = used(org, published(org), [maya(org), maya(org, employee="Sami")]).json()
    runs._job({"run_id": run["id"]})
    [lina] = Notification.objects.filter(receiver=org.Lina, data__pz__kind="template.assigned")
    assert lina.project_id == org.intranet.id
    assert lina.data["pz"]["title"] == f"{org.Sara.display_name} gave you work items in {org.intranet.name}"
    assert lina.data["pz"]["text"] == "They used a template. Work items given to you: 2."
    [sara] = Notification.objects.filter(receiver=org.Sara)
    assert sara.data["pz"]["kind"] == "template.run_finished"
    assert sara.data["pz"]["open"] == {"type": "template_run", "id": run["id"]}
    assert sara.data["pz"]["title"] == f"Onboarding has finished in {org.intranet.name}"
    assert sara.data["pz"]["text"] == "Every row was made. Rows: 2."
    # A run made inside the call tells only whoever it gave work to.
    used(org, published(org), [maya(org)], key="once")
    assert Notification.objects.filter(receiver=org.Sara).count() == 1
    assert Notification.objects.filter(receiver=org.Lina).count() == 2


def test_a_run_whose_job_keeps_failing_stops_and_says_so(org, monkeypatch):
    run = used(org, published(org), [maya(org), maya(org, employee="Sami")]).json()

    def broken(*args, **kwargs):
        raise RuntimeError("The database went away")

    monkeypatch.setattr(runs.make, "write", broken)
    job = Job.objects.get(kind="templates.run", payload={"run_id": run["id"]})
    Job.objects.filter(id=job.id).update(state=Job.State.RUNNING)
    # The job runner tries again a few times.
    with pytest.raises(RuntimeError):
        runs._job(job.payload)
    assert TemplateRun.objects.get(id=run["id"]).state == "running"
    Job.objects.filter(id=job.id).update(attempts=4)
    runs._job(job.payload)
    run = org.call["Sara"]("GET", f"template-runs/{run['id']}/").json()
    assert (run["state"], run["done"], run["failed"]) == ("failed", 0, 2)
    assert {row["error"]["code"] for row in run["instances"]} == {"stopped"}
    [told] = Notification.objects.filter(receiver=org.Sara, data__pz__kind="template.run_finished")
    assert told.data["pz"]["text"].startswith("The run stopped after 0 of 2 rows. Nothing is half made.")


def test_what_a_work_item_was_made_from_is_told_to_whoever_can_open_it(org):
    template = published(org)
    used(org, template, [maya(org)])
    items = Issue.issue_objects.filter(project=org.intranet)
    top, laptop = (items.get(name=name) for name in ("Onboard Maya", "Order a laptop"))
    body = {"work_items": [str(top.id), str(laptop.id)], "projects": [str(org.intranet.id)]}

    def made(person):
        found = org.call[person]("POST", "made-from/read/", body)
        assert found.status_code == 200, found.json()
        return found.json()["made"]

    lina = made("Lina")
    assert set(lina) == {str(top.id), str(laptop.id)}
    assert lina[str(top.id)] | {"at": None} == {
        "template": {"id": template["id"], "label": "Onboarding"},
        "version": 1,
        "by": {"id": str(org.Sara.id), "display_name": "Sara"},
        "at": None,
    }
    # Omar manages the project, but the template is not shared with him.
    omar = made("Omar")[str(top.id)]
    assert (omar["template"], omar["version"], omar["by"]["display_name"]) == (None, None, "Sara")
    assert made("Dana") == {}
    many = {"work_items": [str(uuid.uuid4())] * 201}
    assert refusal(org.call["Lina"]("POST", "made-from/read/", many)) == (422, "too_many_ids")


def portal(org):
    """In Intranet: "Launch the portal" with two sub-items that Lina works on, the second blocked by the first, a
    relation to an item outside it and one to an item of Daily checks, a field anyone sees, one only for managers and a
    person field."""
    project = org.intranet
    doing = State.objects.create(name="Doing", project=project, group="started", color="#000")
    web = Label.objects.create(name="Web", project=project, color="#336699")
    top = Issue.objects.create(
        name="Launch the {{portal}}",
        project=project,
        state=doing,
        priority="high",
        start_date=date(2027, 3, 1),
        target_date=date(2027, 3, 10),
        description_html='<p>Ask <mention-component entity_identifier="x"></mention-component> to look.</p>'
        '<image-component src="a.png"></image-component><p>Then ship.</p>',
    )
    design = Issue.objects.create(
        name="Design pages", project=project, parent=top, start_date=date(2027, 3, 2), target_date=date(2027, 3, 4)
    )
    build = Issue.objects.create(name="Build pages", project=project, parent=top, target_date=date(2027, 3, 8))
    IssueLabel.objects.create(issue=top, label=web, project=project, workspace=project.workspace)
    for item, person in ((top, org.Lina), (top, org.Sara), (design, org.Lina)):
        IssueAssignee.objects.create(issue=item, assignee=person, project=project, workspace=project.workspace)
    outside = Issue.objects.create(name="Old site", project=project)
    secret = Issue.objects.create(name="Secret check", project=org.checks)
    for one, other, kind in (
        (build, design, "blocked_by"),
        (top, outside, "relates_to"),
        (design, secret, "relates_to"),
    ):
        IssueRelation.objects.create(
            issue=one, related_issue=other, relation_type=kind, project=project, workspace=project.workspace
        )
    IssueComment.objects.create(issue=top, comment_html="<p>Who has the keys?</p>", project=project)
    fields = {
        name: Field.objects.create(scope_type="project", project=project, type=type, name_en=name)
        for name, type in (("Area", "text"), ("Cost", "number"), ("Owner", "person"))
    }
    FieldRole.objects.create(field=fields["Cost"], role=roles.builtin("manager"), can_view=True)
    for name, raw in (("Area", "Public site"), ("Cost", "1200"), ("Owner", str(org.Lina.id))):
        question = {"field_id": str(fields[name].id), "type": fields[name].type, "required": False}
        values.set(top.id, {question["field_id"]: raw}, [question], check_required=False)
    return SimpleNamespace(top=top, design=design, build=build, fields=fields)


def saved(org, person, source, preview=False, **body):
    address = "templates/from/?preview=1" if preview else "templates/from/"
    return org.call[person]("POST", address, {"source": source, **body})


def test_saving_an_item_retains_only_a_discoverable_team_name(org):
    work = portal(org)
    source = {"kind": "work_item", "id": str(work.top.id)}
    TeamWork.objects.create(issue=work.top, team=org.networks, given_by=org.Omar)
    result = saved(org, "Sara", source).json()
    assert "team" not in result["payload"]["items"][0]
    assert any(item["what"] == "private_teams" and item["count"] == 1 for item in result["left_out"])
    assert "Networks" not in str(result) and str(org.networks.id) not in str(result)
    with changes.change(org.Adam) as ch:
        teams.update(ch, org.networks, can_ask=True)
    result = saved(org, "Sara", source).json()
    assert result["payload"]["items"][0]["team"] == {"name": "Networks"}
    assert str(org.networks.id) not in str(result) and str(org.Lina.id) not in str(result)


@pytest.mark.feature("workload")
def test_saving_an_item_keeps_its_time_estimate(org):
    work = portal(org)
    Effort.objects.create(issue=work.top, minutes=240)
    result = saved(org, "Sara", {"kind": "work_item", "id": str(work.top.id)}).json()
    assert [item.get("effort") for item in result["payload"]["items"]] == [240, None, None]


def test_saving_a_work_item_keeps_its_shape_and_nobody_by_name(org):
    it = portal(org)
    source = {"kind": "work_item", "id": str(it.top.id)}
    look = saved(org, "Sara", source, preview=True)
    assert look.status_code == 200, look.json()
    assert look.json()["counts"] == {"variables": 0, "items": 3, "links": 1, "cycles": 0, "modules": 0}
    assert {one["what"]: one["count"] for one in look.json()["left_out"]} == {
        "assignees": 3,
        "mentions": 1,
        "pictures": 1,
        "relations": 1,
        "people_files_relations": 1,
    }
    assert look.json()["left_out"][0]["label"] == "Assignees: 3."
    assert "never saved" in look.json()["never_saved"]
    assert Template.objects.count() == 0
    # A manager also sees the field that is only for managers, and its value is left out too.
    managed = saved(org, "Omar", source, preview=True).json()["left_out"]
    assert {"what": "restricted_values", "count": 1} in [{k: one[k] for k in ("what", "count")} for one in managed]

    found = saved(org, "Sara", source, people_as_variables=True)
    assert found.status_code == 201, found.json()
    template = found.json()
    assert template["name"]["label"] == "Launch the {{portal}}" and template["kind"] == "work_item"
    assert [one["what"] for one in template["left_out"]] == [
        "mentions",
        "pictures",
        "relations",
        "people_files_relations",
    ]
    payload = template["payload"]
    assert payload["variables"] == [
        {"key": "person_1", "type": "person", "name": {"en": "Person 1", "ar": "الشخص 1"}},
        {"key": "person_2", "type": "person", "name": {"en": "Person 2", "ar": "الشخص 2"}},
    ]
    top, design, build = payload["items"]
    assert top == {
        "n": 1,
        "title": "Launch the { {portal}}",
        "description_html": "<p>Ask  to look.</p><p>Then ship.</p>",
        "state": {"name": "Doing", "group": "started"},
        "priority": "high",
        "labels": [{"name": "Web", "color": "#336699"}],
        "start": "START",
        "due": "START + 9",
        "assignees": [{"var": "person_1"}, {"var": "person_2"}],
        "fields": {str(it.fields["Area"].id): {"value": "Public site"}},
    }
    assert (design["parent"], design["start"], design["due"], design["assignees"]) == (
        1,
        "START + 1",
        "START + 3",
        [{"var": "person_1"}],
    )
    assert (build["parent"], build.get("start"), build["due"], "assignees" in build) == (1, None, "START + 7", False)
    assert payload["links"] == [{"from": 2, "to": 3, "type": "FS"}]
    row = Template.objects.get(id=template["id"])
    assert (row.owner_id, row.source_kind, row.source_project_id, row.current_version.number) == (
        org.Sara.id,
        "work_item",
        org.intranet.id,
        1,
    )
    assert not row.places.exists() and row.audience_id is None
    entry = AuditEntry.objects.get(action="template.saved_from")
    assert entry.after == {"source_kind": "work_item", "items": 3}
    # Nobody else finds the new template, and a template saved from it makes the same tree again.
    assert listed(org, "Lina") == []
    made_again = used(org, template, [{"start": "2027-05-03", "values": {"person_1": str(org.Lina.id)}}])
    assert made_again.status_code == 201, made_again.json()
    copy = Issue.issue_objects.get(name="Launch the { {portal}}")
    assert (str(copy.start_date), str(copy.target_date)) == ("2027-05-03", "2027-05-12")


def test_saving_needs_the_right_to_add_work_items_and_a_source_one_can_open(org):
    it = portal(org)
    source = {"kind": "work_item", "id": str(it.top.id)}
    give(org.Zaid, "reader", {"project": org.intranet.id})
    assert refusal(saved(org, "Zaid", source, preview=True)) == (403, "cannot_save_as_template")
    for person in ("Dana", "Adam"):
        assert refusal(saved(org, person, source)) == (404, "not_found")
    assert refusal(saved(org, "Sara", {"kind": "work_item", "id": str(uuid.uuid4())})) == (404, "not_found")
    assert refusal(saved(org, "Sara", source, name={"en": " ", "ar": ""})) == (422, "invalid_template")
    assert Template.objects.count() == 0


def test_saving_a_cycle_keeps_its_work_items_and_dates_as_distances(org):
    it = portal(org)
    week = {"start_date": datetime(2027, 2, 26, tzinfo=UTC), "end_date": datetime(2027, 3, 11, tzinfo=UTC)}
    sprint = Cycle.objects.create(name="Sprint 4", project=org.intranet, owned_by=org.Omar, **week)
    for item in (it.build, it.design):
        CycleIssue.objects.create(cycle=sprint, issue=item, project=org.intranet, workspace=org.intranet.workspace)
    found = saved(org, "Omar", {"kind": "cycle", "id": str(sprint.id)}, name={"en": "Sprint", "ar": "دورة"})
    assert found.status_code == 201, found.json()
    payload = found.json()["payload"]
    assert payload["cycles"] == [{"n": 1, "name": "Sprint 4", "start": "START", "end": "START + 13"}]
    assert [(one["title"], one.get("start"), one["due"], one["cycle"]) for one in payload["items"]] == [
        ("Design pages", "START + 4", "START + 6", 1),
        ("Build pages", None, "START + 10", 1),
    ]
    assert payload["links"] == [{"from": 1, "to": 2, "type": "FS"}]
    assert found.json()["name"]["label"] == "Sprint"
    assert refusal(saved(org, "Dana", {"kind": "cycle", "id": str(sprint.id)})) == (404, "not_found")


def test_the_managers_of_a_project_hear_once_a_template_saved_from_it_reaches_people_outside(org):
    it = portal(org)
    template = saved(org, "Sara", {"kind": "work_item", "id": str(it.top.id)}).json()

    def told():
        return list(
            Notification.objects.filter(data__pz__kind="template.shared_outside").values_list(
                "receiver__display_name", "title", "data__pz__text"
            )
        )

    # Lina reads Intranet: nobody is told.
    assert shared(org, "Sara", template, [team(org)]).status_code == 200
    assert told() == []
    # Dana does not: the managers of Intranet (including IT's manager) hear who shared it, with whom and how many work
    # items it holds.
    dana = {"kind": "person", "id": str(org.Dana.id)}
    assert shared(org, "Sara", template, [team(org), dana]).status_code == 200
    assert sorted(told()) == [
        (
            who,
            "Sara shared a template saved from Intranet",
            "It is shared with Dana, Networks, which includes people who cannot open Intranet. Work items in it: 3.",
        )
        for who in ("Huda", "Omar")
    ]
    assert Template.objects.get(id=template["id"]).told_managers_at is not None
    # The same sharing again changes nothing and tells nobody; the next change that reaches outside tells again.
    assert shared(org, "Sara", template, [team(org), dana]).status_code == 200
    assert len(told()) == 2
    zaid = {"kind": "person", "id": str(org.Zaid.id)}
    assert shared(org, "Sara", template, [dana, zaid]).status_code == 200
    assert len(told()) == 4
    # A template saved from nothing tells nobody.
    plain = made(org, "Sara")
    assert shared(org, "Sara", plain, [dana]).status_code == 200
    assert len(told()) == 4
