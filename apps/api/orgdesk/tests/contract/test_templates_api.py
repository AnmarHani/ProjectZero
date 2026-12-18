# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from types import SimpleNamespace

import pytest
from django.db import transaction
from django.utils import timezone

from orgdesk.core.audit_models import AuditEntry
from orgdesk.org import changes, departments, teams
from orgdesk.org.access import usage
from orgdesk.org.models import Folder, ProjectPlace
from orgdesk.proj.template_models import Template, TemplateVersion
from orgdesk.tests.desk import caller, refusal
from orgdesk.tests.give import ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-24")]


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
        give(people[name], "member", {"project": intranet.id})
    give(people["Omar"], "project_manager", {"project": intranet.id})
    give(people["Dana"], "member", {"project": checks.id})
    give(people["Huda"], "department_manager", {"department": it.id})
    give(people["Adam"], "org_admin", ORG)
    return SimpleNamespace(
        it=it,
        support=support,
        networks=networks,
        intranet=intranet,
        checks=checks,
        call={name: caller(user) for name, user in people.items()},
        **people,
    )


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
    assert template["sharing"] == {"state": "private", "audience": [], "places": []}
    assert template["can"] == {"use": False, "change": True, "share": True, "delete": True}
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
    assert [entry["label"] for entry in found["sharing"]["audience"]] == ["Dana", "Networks"]
    assert found["sharing"]["places"] == [{"kind": "project", "id": str(org.intranet.id), "label": "Intranet"}]
    # Dana reads it as a person of the audience, but cannot read Intranet, so she does not learn of it either.
    for_dana = org.call["Dana"]("GET", f"templates/{template['id']}/").json()
    assert for_dana["sharing"] == {"state": "shared", "audience": [], "places": []}
    assert "draft" not in for_dana and "draft_rev" not in for_dana
    # Lina reads Intranet, so she sees that it is shared there.
    for_lina = org.call["Lina"]("GET", f"templates/{template['id']}/").json()
    assert for_lina["sharing"]["places"] == found["sharing"]["places"]
    assert for_lina["sharing"]["audience"] == []


def test_sharing_with_a_place_needs_the_right_there(org):
    """Adding work items to a project or list, running a department, and for the organization managing its
    settings. A place where the person lacks it does not exist for them."""
    cases = [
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
    assert for_omar["can"] == {"use": False, "change": True, "share": True, "delete": True}
    assert for_omar["draft"]["kind"] == "work_item"
    assert [entry["label"] for entry in for_omar["sharing"]["audience"]] == ["Networks"]
    assert org.call["Lina"]("GET", f"templates/{template['id']}/").json()["can"]["change"] is False
    changed = org.call["Omar"]("PATCH", f"templates/{template['id']}/", {"name": {"en": "Joiners", "ar": ""}})
    assert changed.status_code == 200 and changed.json()["name"]["label"] == "Joiners"


def test_the_organization_reaches_everyone_who_reads_a_project(org):
    """Running a department opens none of its projects, so Huda reads none, like Zaid."""
    template = made(org, "Adam", new(en="Expense claim"))
    assert shared(org, "Adam", template, places=[place("organization")]).status_code == 200
    found = {person: listed(org, person) for person in ("Sara", "Dana", "Huda", "Zaid")}
    assert found == {"Sara": ["Expense claim"], "Dana": ["Expense claim"], "Huda": [], "Zaid": []}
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
    for wrong in ("?kind=job", "?origin=everything"):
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
    give(org.Sara, "member", {"project": org.checks.id})
    assert "Sprint" not in listed(org, "Sara", f"?project={org.checks.id}")
    assert mine["name"]["label"] in listed(org, "Sara", f"?project={org.checks.id}")
    # A project the person cannot read, or no project at all, changes nothing.
    plain = listed(org, "Dana")
    for project in (org.intranet.id, uuid.uuid4(), "nonsense"):
        assert listed(org, "Dana", f"?project={project}") == plain


def test_an_example_is_for_everyone_in_their_language_and_changed_by_nobody(org):
    for locale in ("en", "ar"):
        Template.objects.create(
            kind="work_item", name_en="Onboarding", name_ar="تهيئة", example_key=f"onboarding:{locale}"
        )
    Template.objects.create(kind="cycle", name_en="Hidden", example_key="hidden:en", hidden_at=timezone.now())
    [example] = org.call["Zaid"]("GET", "templates/?origin=examples").json()["results"]
    assert (example["example"], example["owner"], example["can"]["change"]) == (True, None, False)
    assert Template.objects.get(id=example["id"]).example_key == "onboarding:en"
    for person in ("Zaid", "Adam"):
        assert status(org, person, "PATCH", f"templates/{example['id']}/", {"name": {"en": "x"}}) == 403
        assert status(org, person, "DELETE", f"templates/{example['id']}/") == 403
    copy = org.call["Zaid"]("POST", f"templates/{example['id']}/duplicate/").json()
    assert copy["can"]["change"] is True and copy["example"] is False


def test_a_team_that_has_templates_says_so(org):
    template = made(org, "Sara")
    shared(org, "Sara", template, [team(org)])
    assert [use["kind"] for use in usage.uses_of(org.networks)] == ["template"]
