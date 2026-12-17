# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from orgdesk.core import i18n
from orgdesk.core.audit import read
from orgdesk.core.audit_models import AuditEntry
from orgdesk.items.field_models import Field, FieldOption, FieldRole, Value
from orgdesk.org import access, changes, roles
from orgdesk.org.models import ItemAccess
from orgdesk.tests.desk import caller, desk, refusal, send  # noqa: F401
from orgdesk.tests.give import ORG, give
from plane.db.models import FileAsset, Issue, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-08.4")]

READ = "items/values/read/"


@pytest.fixture
def web(workspace, make_user):
    """The project Website with one item: Huda manages it, Sara works in it and Vera reads it. App is a project in which
    only Huda works."""
    website, app = (
        Project.objects.create(name=name, identifier=code, workspace=workspace, network=0)
        for name, code in (("Website", "WEB"), ("App", "APP"))
    )
    people = {name: make_user(f"{name}@web.example.com") for name in ("huda", "sara", "vera")}
    for name, role in (("huda", "project_manager"), ("sara", "member"), ("vera", "viewer")):
        give(people[name], role, {"project": website.id})
    give(people["huda"], "member", {"project": app.id})
    return SimpleNamespace(
        project=website,
        item=Issue.objects.create(name="Laptop", project=website),
        closed=Issue.objects.create(name="SECRET plan", project=app),
        **people,
    )


@pytest.fixture
def field(web):
    """`field("number", view="project_manager")` gives the ID of a field of the project."""

    def make(type="text", view=None, edit=None, **columns):
        columns = columns or {"project": web.project}
        scope = {} if "scope_type" in columns else {"scope_type": "project"}
        made = Field.objects.create(type=type, name_en=type, **scope, **columns)
        for role, limit in ((view, "can_view"), (edit, "can_edit")):
            if role:
                FieldRole.objects.create(field=made, role=roles.builtin(role), **{limit: True})
        return str(made.id)

    return make


def load(user, *items):
    """The answer for items or IDs."""
    return caller(user)("POST", READ, {"ids": [str(getattr(item, "id", item)) for item in items]})


def seen(user, item):
    return load(user, item).json()["values"][str(item.id)]


def save(user, item, given, status=200, **headers):
    response = caller(user)("PUT", f"items/{getattr(item, 'id', item)}/values/", given, **headers)
    assert response.status_code == status, response.content
    return response.json()["values" if status == 200 else "details"]


def wrong(user, item, given):
    return save(user, item, given, status=422)["fields"]


def attach(item, **kw):
    return FileAsset.objects.create(
        **{
            "issue": item,
            "project": item.project,
            "workspace": item.workspace,
            "asset": "x",
            "is_uploaded": True,
            **kw,
        },
        entity_type="ISSUE_ATTACHMENT",
        attributes={"name": "quote.pdf", "type": "application/pdf", "size": 1200},
    )


class TestReading:
    def test_the_items_of_ones_projects(self, web, field):
        text, price = field(), field("money", project=web.project, config={"currency": "KWD"})
        empty = Issue.objects.create(name="Desk", project=web.project)
        answer = save(web.sara, web.item, {text: "Black", price: "10.5"})
        assert answer == {text: "Black", price: "10.500"}
        for person in (web.huda, web.sara, web.vera):
            assert load(person, web.item, empty).json() == {"values": {str(web.item.id): answer, str(empty.id): {}}}

    def test_a_closed_item_is_like_none(self, web, field, make_user):
        save(web.huda, web.closed, {field(scope_type="organization"): "MARKER"})
        answers = {
            load(person, id).content
            for person in (web.sara, make_user("x@example.com"))
            for id in (web.closed, uuid.uuid4())
        }
        assert answers == {b'{"values":{}}'}
        assert refusal(caller(web.sara)("PUT", f"items/{web.closed.id}/values/", {})) == (404, "not_found")
        refused = [caller(web.sara)("PUT", f"items/{id}/values/", {}) for id in (web.closed.id, uuid.uuid4())]
        assert refused[0].content == refused[1].content

    def test_a_request_is_not_read_here(self, web, desk):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        assert load(desk.sara, request.pk).content == b'{"values":{}}'
        assert refusal(caller(desk.sara)("PUT", f"items/{request.pk}/values/", {})) == (404, "not_found")
        give(desk.sara, "org_admin", ORG)
        assert load(desk.sara, request.pk).content == b'{"values":{}}'

    def test_at_most_200(self, web):
        ids = [uuid.uuid4() for _ in range(201)]
        assert load(web.sara, *ids[:200]).status_code == 200
        refused = load(web.sara, *ids)
        assert refusal(refused) == (422, "too_many_ids")
        assert refused.json()["message"] == i18n.t("item_values.too_many_ids", "en", limit=200)
        assert caller(web.sara)("POST", READ, {"ids": ["x"]}).status_code == 422
        assert caller(web.sara)("POST", READ, {}).status_code == 422

    def test_the_cost_does_not_grow_with_the_items(self, web, field, django_assert_max_num_queries):
        relation = field("relation")
        items = [Issue.objects.create(name="Item", project=web.project) for _ in range(6)]
        for item in items:
            save(web.sara, item, {relation: str(web.item.id)})
        with django_assert_max_num_queries(60) as one:
            load(web.sara, items[0])
        with django_assert_max_num_queries(len(one)):
            assert len(load(web.sara, *items).json()["values"]) == 6


@pytest.mark.fr("FR-08.3")
class TestLimits:
    def test_a_field_one_may_not_see(self, web, field):
        shown, salary = field(), field(view="project_manager")
        save(web.huda, web.item, {shown: "a", salary: "MARKER"})
        assert seen(web.huda, web.item) == {shown: "a", salary: "MARKER"}
        for person in (web.sara, web.vera):
            assert seen(person, web.item) == {shown: "a"}
        assert save(web.sara, web.item, {shown: "b"}) == {shown: "b"}
        made_up = str(uuid.uuid4())
        for unknown in (salary, made_up, "x", salary.upper()):
            assert wrong(web.sara, web.item, {unknown: "x", shown: "c"}) == {unknown: "unknown_field"}
        assert seen(web.huda, web.item) == {shown: "b", salary: "MARKER"}

    def test_a_field_that_is_hidden_or_of_another_project(self, web, field):
        old, theirs = field(), field(project=web.closed.project)
        save(web.sara, web.item, {old: "x"})
        Field.objects.filter(id=old).update(hidden_at=timezone.now())
        assert seen(web.huda, web.item) == {}
        assert wrong(web.huda, web.item, {old: "y", theirs: "y"}) == {old: "unknown_field", theirs: "unknown_field"}

    def test_a_field_one_may_only_read(self, web, field):
        budget = field("number", edit="project_manager")
        save(web.huda, web.item, {budget: 5})
        assert seen(web.sara, web.item) == {budget: "5"}
        assert wrong(web.sara, web.item, {budget: 6}) == {budget: "not_editable"}

    def test_a_viewer_changes_nothing(self, web, field):
        text = field()
        refused = caller(web.vera)("PUT", f"items/{web.item.id}/values/", {text: "x"})
        assert refusal(refused) == (403, "forbidden")
        assert not Value.objects.exists()

    @pytest.mark.fr("FR-04.11")
    def test_emergency_access_opens_nothing_here(self, web, field, make_user):
        """Only the page of the item shows it, and records each time."""
        text, admin = field(), make_user("admin@example.com")
        save(web.huda, web.item, {text: "MARKER"})
        with changes.automatic():
            ItemAccess.objects.create(
                issue=web.item, user=admin, reason="x", expires_at=timezone.now() + timedelta(hours=1)
            )
        assert access.can_open(admin.id, web.item.id)
        assert load(admin, web.item).json() == {"values": {}}
        assert refusal(caller(admin)("PUT", f"items/{web.item.id}/values/", {text: "b"})) == (404, "not_found")


class TestRelationsAndFiles:
    def test_a_related_item(self, web, field):
        relation = field("relation")
        shown = {
            "id": str(web.closed.id),
            "ref": f"APP-{web.closed.sequence_id}",
            "name": "SECRET plan",
            "project_id": str(web.closed.project_id),
        }
        assert save(web.huda, web.item, {relation: str(web.closed.id)}) == {relation: shown}
        answer = load(web.sara, web.item)
        assert answer.json()["values"] == {str(web.item.id): {relation: {"private": True}}}
        assert "SECRET" not in answer.content.decode() and "APP" not in answer.content.decode()
        assert str(web.closed.id) not in answer.content.decode()
        # They may take it away, and cannot put it back.
        for id in (web.closed.id, uuid.uuid4()):
            assert wrong(web.sara, web.item, {relation: str(id)}) == {relation: "unknown_item"}
        assert wrong(web.sara, web.item, {relation: "x"}) == {relation: "not_an_id"}
        assert save(web.sara, web.item, {relation: None}) == {}

    def test_a_related_item_that_was_deleted_says_no_more_than_a_closed_one(self, web, field):
        relation, other = field("relation"), Issue.objects.create(name="Old", project=web.project)
        save(web.sara, web.item, {relation: str(other.id)})
        Issue.objects.filter(id=other.id).delete()
        assert seen(web.sara, web.item) == {relation: {"private": True}}

    def test_a_file(self, web, field):
        file, quote = field("file"), attach(web.item)
        elsewhere = attach(Issue.objects.create(name="Desk", project=web.project))
        assert save(web.sara, web.item, {file: str(quote.id)}) == {
            file: {"id": str(quote.id), "name": "quote.pdf", "size": 1200}
        }
        assert wrong(web.sara, web.item, {file: str(elsewhere.id)}) == {file: "unknown_file"}
        # As Plane deletes an attachment.
        FileAsset.objects.filter(id=quote.id).update(is_deleted=True, deleted_at=timezone.now())
        assert seen(web.sara, web.item) == {}


class TestSaving:
    def test_a_required_field_is_asked_for_when_it_is_sent(self, web, field):
        must, other = field(project=web.project, required=True), field()
        assert save(web.sara, web.item, {other: "a"}) == {other: "a"}, "an older item is not locked"
        assert save(web.sara, web.item, {must: "b"}) == {must: "b", other: "a"}
        for empty in ("", None):
            assert wrong(web.sara, web.item, {must: empty}) == {must: "required"}
        assert seen(web.sara, web.item) == {must: "b", other: "a"}

    def test_all_errors_come_together_and_nothing_is_saved(self, web, field):
        must, date, relation, text = (
            field(project=web.project, required=True),
            field("date"),
            field("relation"),
            field(),
        )
        budget, made_up = field(edit="project_manager"), str(uuid.uuid4())
        given = {must: "", date: "soon", relation: str(web.closed.id), budget: "5", made_up: "x", text: "fine"}
        assert wrong(web.sara, web.item, given) == {
            must: "required",
            date: "not_a_date",
            relation: "unknown_item",
            budget: "not_editable",
            made_up: "unknown_field",
        }
        assert not Value.objects.exists()

    def test_an_archived_option_stays_and_is_not_chosen_again(self, web, field):
        size = field("dropdown")
        small, large = (str(FieldOption.objects.create(field_id=size, name_en=name).id) for name in ("S", "L"))
        save(web.sara, web.item, {size: small})
        FieldOption.objects.filter(id=small).update(archived=True)
        assert seen(web.sara, web.item) == {size: small}
        assert wrong(web.sara, web.item, {size: small}) == {size: "unknown_option"}
        assert save(web.sara, web.item, {size: large}) == {size: large}

    def test_only_an_object_is_read(self, web):
        assert caller(web.sara)("PUT", f"items/{web.item.id}/values/", ["x"]).status_code == 422
        assert save(web.sara, web.item, {}) == {}


@pytest.mark.fr("FR-32")
class TestWithAiHelp:
    def test_is_recorded_without_a_value_or_a_name(self, web, field, make_user):
        text = field(project=web.project, name_ar="حقل")
        save(web.sara, web.item, {text: "MARKER"}, **{"X-OD-AI-Assisted": "1"})
        entry = AuditEntry.objects.get()
        assert (entry.action, entry.ai_assisted, entry.actor_id) == ("item.values_changed", True, web.sara.id)
        assert (entry.target_type, entry.target_id, entry.project_id) == ("work_item", str(web.item.id), web.project.id)
        assert (entry.target_ref, entry.before, entry.after) == (
            f"WEB-{web.item.sequence_id}",
            None,
            {"fields": [text]},
        )

        auditor = make_user("auditor@example.com")
        give(auditor, ["org.audit.read"], ORG)
        [shown] = read.shown(auditor, read.entries(auditor, {}), "en")
        assert shown["redacted"] and "after" not in shown
        give(auditor, "viewer", {"project": web.project.id})
        [shown] = read.shown(auditor, read.entries(auditor, {}), "en")
        assert shown["sentence"].endswith(f"changed custom fields of the work item WEB-{web.item.sequence_id}.")
        assert text not in str(shown)

    def test_nothing_is_recorded_otherwise(self, web, field):
        text = field()
        save(web.sara, web.item, {text: "x"})
        save(web.sara, web.item, {text: "x" * 256}, status=422, **{"X-OD-AI-Assisted": "1"})
        assert not AuditEntry.objects.exists()
