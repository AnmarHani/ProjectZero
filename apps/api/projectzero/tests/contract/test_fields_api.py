# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from projectzero.core import i18n, jobs
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.items import definitions, values
from projectzero.items.field_models import Field, FieldOption, Value
from projectzero.org import changes, departments, roles
from projectzero.org.models import Role
from projectzero.tests.desk import both, caller, desk, refusal  # noqa: F401
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("custom_fields")]

NOT_FOUND = (404, "not_found")


@pytest.fixture
def web(workspace, make_user):
    """The project Website: Huda manages it, Sara works in it and Vera reads it. Omar runs the organization and is in
    no project."""
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    people = {name: make_user(f"{name}@web.example.com") for name in ("huda", "sara", "vera", "omar")}
    place = {"project": str(project.id)}
    for name, role in (("huda", "manager"), ("sara", "editor"), ("vera", "reader")):
        give(people[name], role, {"project": project.id})
    give(people["omar"], "admin", ORG)
    return SimpleNamespace(project=project, place=place, **people)


def listed(user, place, manage=False):
    query = f"fields/?place={json.dumps(place)}{'&manage=1' if manage else ''}"
    return caller(user)("GET", query)


def names(user, place, manage=False):
    return [row["name"]["label"] for row in listed(user, place, manage).json()["results"]]


def define(user, place, name="Price", type="text", status=201, **body):
    body = {"scope": place, "type": type, "name": both(name), **body}
    response = caller(user)("POST", "fields/", body)
    assert response.status_code == status, response.content
    return response.json()


def change(user, field, status=200, **body):
    response = caller(user)("PATCH", f"fields/{field['id']}/", body)
    assert response.status_code == status, response.content
    return response.json()


def wrong(answer):
    assert answer["code"] == "invalid_field" and answer["message"] == i18n.t("field_defs.invalid_field", "en")
    return answer["details"]["fields"]


def fill(web, field, *raws):
    """Items of the project with these values."""
    question = {
        "field_id": field["id"],
        "required": False,
        **{key: field[key] for key in ("type", "options", "config")},
    }
    for raw in raws:
        item = Issue.objects.create(name="Item", project=web.project)
        values.set(item.id, {field["id"]: raw}, [question], check_required=False)
    return list(Issue.objects.filter(project=web.project).order_by("created_at"))


class TestWhoDefines:
    def test_a_project(self, workspace, web):
        field = define(web.huda, web.place, help=both("In dollars"), required=True)
        assert field == {
            "id": field["id"],
            "key": f"customproperty_{field['id']}",
            "type": "text",
            "scope": {"kind": "project", "id": str(web.project.id)},
            "name": {"en": "Price", "ar": "", "label": "Price"},
            "help": {"en": "In dollars", "ar": "", "label": "In dollars"},
            "required": True,
            "default": None,
            "config": {},
            "options": [],
            "view_roles": [],
            "edit_roles": [],
            "can_edit": True,
            "hidden_at": None,
            "purge_at": None,
        }
        assert listed(web.huda, web.place).json() == {
            "results": [field],
            "can_manage": {"organization": False, "here": True},
        }
        other = Project.objects.create(name="App", identifier="APP", workspace=workspace, network=0)
        give(web.huda, "editor", {"project": other.id})
        theirs = Field.objects.create(scope_type="project", project=other, type="text", name_en="Theirs")
        self.refused(web.huda, {"project": str(other.id)}, theirs.id)
        # In the project, and not a manager. And somebody who runs the organization and is not in the project.
        for person in (web.sara, web.vera, web.omar):
            self.refused(person, web.place, field["id"])
        assert Field.objects.count() == 2 and not Field.objects.exclude(hidden_at=None).exists()

    def test_the_organization(self, web):
        field = define(web.omar, ORG, "Cost centre")
        assert field["scope"] == {"kind": "organization", "id": None}
        self.refused(web.huda, ORG, field["id"])
        for person in (web.huda, web.sara, web.vera, web.omar):
            assert names(person, ORG) == ["Cost centre"]
        assert names(web.sara, web.place) == ["Cost centre"]
        assert names(web.huda, web.place, manage=True) == ["Cost centre"]

    def test_a_department(self, workspace, desk, web):  # noqa: F811
        place = {"department": str(desk.it.id)}
        field = define(desk.mona, place, "Cost centre")
        assert "Cost centre" in names(desk.omar, place) and "Cost centre" in names(desk.mona, place, manage=True)
        with changes.change(workspace.owner) as ch:
            hr = departments.create(ch, code="HR", name_en="HR")
        self.refused(desk.mona, {"department": str(hr.id)}, None)
        for person in (desk.omar, desk.sara, web.huda, web.omar):
            self.refused(person, place, field["id"])
        for person in (desk.sara, web.huda):
            assert refusal(listed(person, place)) == NOT_FOUND

    def refused(self, person, place, field_id):
        """Like a place and a field that do not exist."""
        call, body = caller(person), {"scope": place, "type": "text", "name": both("x")}
        answers = [listed(person, place, manage=True), call("POST", "fields/", body)]
        for id in filter(None, (field_id, uuid.uuid4())):
            answers += [
                call("PATCH", f"fields/{id}/", {"name": both("x")}),
                call("DELETE", f"fields/{id}/?confirm=1"),
                call("POST", f"fields/{id}/restore/"),
            ]
        assert {refusal(answer) for answer in answers} == {NOT_FOUND}
        assert len({answer.content for answer in answers}) == 1

    def test_a_place_that_cannot_be_read(self, web, desk):  # noqa: F811
        desk.it.refresh_from_db()
        made_up, queue = {"project": str(uuid.uuid4())}, {"project": str(desk.it.queue_project_id)}
        for place in (made_up, queue, {"department": str(uuid.uuid4())}):
            assert listed(web.huda, place).content == listed(web.huda, made_up).content
            assert refusal(listed(web.huda, place)) == NOT_FOUND
        stranger = Project.objects.create(name="App", identifier="APP", workspace=web.project.workspace, network=0)
        assert refusal(listed(web.huda, {"project": str(stranger.id)})) == NOT_FOUND
        assert caller(web.huda)("GET", "fields/").status_code == 422
        assert caller(web.huda)("POST", "fields/", ["x"]).status_code == 422


@pytest.mark.feature("custom_fields")
class TestWhoSees:
    def test_the_plain_list_tells_nothing_of_what_is_kept_back(self, web):
        manager = str(roles.builtin("manager").id)
        shown = define(web.huda, web.place, "Shown", edit_roles=[manager])
        limited = define(web.huda, web.place, "Salary", view_roles=[manager])
        hidden = define(web.huda, web.place, "Old")
        caller(web.huda)("DELETE", f"fields/{hidden['id']}/")

        answer = listed(web.sara, web.place)
        assert [(row["id"], row["can_edit"]) for row in answer.json()["results"]] == [(shown["id"], False)]
        assert answer.json()["can_manage"] == {"organization": False, "here": False}
        for secret in ("Salary", "Old", manager, limited["id"], hidden["id"]):
            assert secret not in answer.content.decode()

        plain = listed(web.huda, web.place).json()["results"]
        assert [row["name"]["en"] for row in plain] == ["Shown", "Salary"]
        assert {(*row["view_roles"], *row["edit_roles"]) for row in plain} == {()}

    def test_the_list_for_managers_has_all_and_no_value(self, web):
        manager = str(roles.builtin("manager").id)
        limited = define(web.huda, web.place, "Salary", view_roles=[manager])
        hidden = define(web.huda, web.place, "Old")
        fill(web, limited, "MARKER")
        caller(web.huda)("DELETE", f"fields/{hidden['id']}/")
        answer = listed(web.huda, web.place, manage=True)
        assert [(row["name"]["en"], row["view_roles"], bool(row["hidden_at"])) for row in answer.json()["results"]] == [
            ("Salary", [manager], False),
            ("Old", [], True),
        ]
        assert "MARKER" not in answer.content.decode()

    def test_a_deleted_field_of_the_organization_is_listed_for_who_can_restore_it(self, web):
        field = define(web.omar, ORG, "Old")
        caller(web.omar)("DELETE", f"fields/{field['id']}/")
        assert names(web.huda, web.place, manage=True) == []
        assert names(web.omar, ORG, manage=True) == ["Old"]

    def test_someone_who_only_reads(self, web):
        define(web.huda, web.place)
        assert [row["can_edit"] for row in listed(web.vera, web.place).json()["results"]] == [False]

    def test_the_limits_can_be_changed_one_by_one(self, web):
        manager, member = (str(roles.builtin(key).id) for key in ("manager", "editor"))
        field = define(web.huda, web.place, view_roles=[manager], edit_roles=[manager])
        field = change(web.huda, field, view_roles=[manager, member])
        assert set(field["view_roles"]) == {manager, member} and field["edit_roles"] == [manager]
        field = change(web.huda, field, view_roles=[], edit_roles=[])
        assert (field["view_roles"], field["edit_roles"]) == ([], [])
        assert names(web.vera, web.place) == ["Price"]

    def test_roles_that_do_not_fit(self, web):
        member, admin = (str(roles.builtin(key).id) for key in ("editor", "admin"))
        for key in ("view_roles", "edit_roles"):
            refused = define(web.omar, ORG, status=422, **{key: [member]})
            assert wrong(refused) == {key: "org_field_cannot_be_restricted"}
            for role in (admin, str(uuid.uuid4())):
                assert wrong(define(web.huda, web.place, status=422, **{key: [role]})) == {key: "unknown_role"}
        assert not Field.objects.exists()


class TestWhatIsChecked:
    @pytest.mark.parametrize(
        "body, codes",
        [
            ({"name": both("", "")}, {"name": "no_name"}),
            ({"name": both(" ", " ")}, {"name": "no_name"}),
            ({"name": both("x" * 256)}, {"name": "too_long"}),
            ({"help": both("", "x" * 2001)}, {"help": "too_long"}),
            ({"type": "formula"}, {"config": "no_formula"}),
            ({"type": "colour"}, {"type": "unsupported_type"}),
            ({"type": "number", "default": "many"}, {"default": "not_a_number"}),
            ({"type": "money", "default": "10.005"}, {"default": "too_many_decimals"}),
            ({"type": "money", "config": {"currency": "usd"}}, {"config": "not_a_currency"}),
            ({"type": "file", "default": str(uuid.uuid4())}, {"default": "unknown_file"}),
            (
                {"type": "dropdown", "default": "Red", "options": [{"label": both("Red")}]},
                {"default": "unknown_option"},
            ),
            ({"type": "dropdown", "options": [{"label": both("")}]}, {"options": "no_name"}),
            ({"type": "labels", "options": [{"label": both("x")}] * 201}, {"options": "too_many_options"}),
            (
                {"type": "labels", "options": [{"id": str(uuid.uuid4()), "label": both("x")}]},
                {"options": "unknown_option"},
            ),
            ({"options": [{"label": both("x")}]}, {"options": "no_options_here"}),
            ({"name": both(""), "type": "rating", "default": 6}, {"name": "no_name", "default": "not_a_rating"}),
        ],
    )
    def test_refused(self, web, body, codes):
        asked = {"scope": web.place, "type": "text", "name": both("x"), **body}
        response = caller(web.huda)("POST", "fields/", asked)
        assert response.status_code == 422 and wrong(response.json()) == codes
        assert not Field.objects.exists()

    def test_a_default_is_kept_as_a_value_is_read(self, web):
        OrgSettings.objects.update_or_create(id=OrgSettings.get().id, defaults={"currency": "KWD"})
        money = define(web.huda, web.place, type="money", default=10)
        assert (money["config"], money["default"]) == ({"currency": "KWD"}, "10.000")
        money = change(web.huda, money, config={"currency": "JPY"}, default="1200")
        assert (money["config"], money["default"]) == ({"currency": "JPY"}, "1200")
        assert change(web.huda, money, name=both("Cost"))["config"] == {"currency": "JPY"}
        when = define(web.huda, web.place, type="datetime", default="2027-01-31T09:30:00+03:00")
        assert when["default"] == "2027-01-31T06:30:00Z"
        assert change(web.huda, when, default=None)["default"] is None

    def test_a_question_of_a_form_is_listed_and_changed_there(self, desk):  # noqa: F811
        place = {"department": str(desk.it.id)}
        question = next(
            row for row in listed(desk.mona, place, manage=True).json()["results"] if row["name"]["en"] == "Model"
        )
        assert question["scope"] == {"kind": "type", "id": str(desk.laptop.item_type_id)}
        call, url = caller(desk.mona), f"fields/{question['id']}/"
        for response in (
            call("PATCH", url, {"name": both("x")}),
            call("DELETE", f"{url}?confirm=1"),
            call("POST", f"{url}restore/"),
        ):
            assert refusal(response) == (409, "field_of_a_form")
        assert refusal(caller(desk.omar)("PATCH", url, {"name": both("x")})) == NOT_FOUND


class TestChangingTheType:
    def test_only_without_losing_values(self, web):
        field = define(web.huda, web.place, type="number", default=5)
        first, _ = fill(web, field, "10.5", "7")
        refused = change(web.huda, field, status=409, type="date")
        assert (refused["code"], refused["details"]) == ("type_change_loses_values", {"count": 2})
        assert "2" in refused["message"]

        field = change(web.huda, field, type="money")
        assert (field["type"], field["config"], field["default"]) == ("money", {"currency": "USD"}, "5.00")
        assert values.read([first.id])[first.id] == {field["id"]: "10.50"}

    def test_freely_while_there_is_none(self, web):
        field = define(web.huda, web.place, type="number", default=5)
        field = change(web.huda, field, type="date")
        assert (field["type"], field["default"]) == ("date", None)

    def test_a_dropdown_becomes_labels(self, web):
        field = define(web.huda, web.place, type="dropdown", options=[{"label": both("Red")}, {"label": both("Blue")}])
        red, blue = (option["id"] for option in field["options"])
        change(web.huda, field, default=red)
        [item] = fill(web, field, blue)
        field = change(web.huda, field, type="labels")
        assert (field["default"], len(field["options"])) == ([red], 2)
        assert values.read([item.id])[item.id] == {field["id"]: [blue]}

    def test_the_options_go_with_the_type(self, web):
        field = define(web.huda, web.place, type="dropdown", options=[{"label": both("Red")}])
        assert change(web.huda, field, type="text")["options"] == []
        back = change(web.huda, field, type="dropdown")
        assert [option["archived"] for option in back["options"]] == [True]


@pytest.mark.feature("custom_fields")
class TestOptions:
    def test_renamed_moved_added_and_left_out(self, web):
        field = define(
            web.huda,
            web.place,
            type="dropdown",
            options=[{"label": both("Red"), "color": "#ff0000"}, {"label": both("Green")}, {"label": both("Blue")}],
        )
        red, green, blue = field["options"]
        assert red == {
            "id": red["id"],
            "label": {"en": "Red", "ar": "", "label": "Red"},
            "color": "#ff0000",
            "archived": False,
        }
        [item] = fill(web, field, green["id"])

        body = [
            {"id": blue["id"], "label": both("Navy")},
            {"label": both("White")},
            {"id": red["id"], "label": both("Red")},
        ]
        field = change(web.huda, field, options=body)
        assert [(option["label"]["en"], option["archived"]) for option in field["options"]] == [
            ("Navy", False),
            ("White", False),
            ("Red", False),
            ("Green", True),
        ]
        assert [option["id"] for option in field["options"]][::2] == [blue["id"], red["id"]]
        assert values.read([item.id])[item.id] == {field["id"]: green["id"]}

        # Sent back as it was read, the archived one stays archived. And nobody can choose it.
        field = change(web.huda, field, options=field["options"])
        assert [option["archived"] for option in field["options"]] == [False, False, False, True]
        assert wrong(change(web.huda, field, status=422, default=green["id"])) == {"default": "unknown_option"}

    def test_the_default_cannot_be_left_out(self, web):
        field = define(web.huda, web.place, type="dropdown", options=[{"label": both("Red")}, {"label": both("Blue")}])
        red, blue = field["options"]
        field = change(web.huda, field, default=red["id"])
        assert field["default"] == red["id"]
        refused = change(web.huda, field, status=422, options=[blue])
        assert wrong(refused) == {"default": "unknown_option"}
        assert not FieldOption.objects.filter(archived=True).exists()

    def test_options_of_another_field_do_not_exist(self, web):
        theirs = define(web.huda, web.place, type="dropdown", options=[{"label": both("Red")}])["options"]
        field = define(web.huda, web.place, type="dropdown")
        assert wrong(change(web.huda, field, status=422, options=theirs)) == {"options": "unknown_option"}


class TestDeleting:
    def test_asks_first_and_hides(self, web):
        field = define(web.huda, web.place)
        fill(web, field, "a", "b")
        call, url = caller(web.huda), f"fields/{field['id']}/"
        refused = call("DELETE", url)
        assert refusal(refused) == (409, "field_has_values") and refused.json()["details"] == {"count": 2}
        assert refusal(call("POST", f"{url}restore/")) == (409, "not_hidden")
        assert names(web.sara, web.place) == ["Price"]

        hidden = call("DELETE", f"{url}?confirm=1").json()
        assert hidden["hidden_at"] and hidden["purge_at"] and not hidden["can_edit"]
        assert names(web.sara, web.place) == []
        assert call("DELETE", url).json() == hidden, "once more changes nothing"
        assert Job.objects.filter(kind="items.purge_field").count() == 1

        assert call("POST", f"{url}restore/").json() == {
            **hidden,
            "hidden_at": None,
            "purge_at": None,
            "can_edit": True,
        }
        assert names(web.sara, web.place) == ["Price"]

    def test_is_final_after_30_days(self, web):
        field = define(web.huda, web.place, type="labels", options=[{"label": both("Red")}])
        kept = define(web.huda, web.place, "Kept")
        fill(web, field, [field["options"][0]["id"]])
        caller(web.huda)("DELETE", f"fields/{field['id']}/?confirm=1")
        now = timezone.now()
        job = Job.objects.get(kind="items.purge_field")
        assert timedelta(days=29, hours=23) < job.run_at - now <= timedelta(days=30)
        definitions.purge(job.payload)
        assert Field.objects.filter(id=field["id"]).exists(), "not before its time"

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(definitions.timezone, "now", lambda: now + timedelta(days=31))
            definitions.purge(job.payload)
            definitions.purge(job.payload)
        assert [str(id) for id in Field.objects.values_list("id", flat=True)] == [kept["id"]]
        assert not FieldOption.objects.exists() and not Value.objects.exists()
        assert AuditEntry.objects.filter(action="field.purged").count() == 1

    def test_a_restored_field_stays(self, web):
        field = define(web.huda, web.place)
        call, url = caller(web.huda), f"fields/{field['id']}/"
        call("DELETE", url)
        call("POST", f"{url}restore/")
        job = Job.objects.get(kind="items.purge_field")
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(definitions.timezone, "now", lambda: job.run_at + timedelta(days=1))
            definitions.purge(job.payload)
        assert Field.objects.exists()

    def test_deleted_again_it_gets_its_full_30_days(self, web):
        """The job of the first time still waits under the same key."""
        field = define(web.huda, web.place)
        call, url = caller(web.huda), f"fields/{field['id']}/"
        call("DELETE", url)
        Job.objects.update(run_at=timezone.now() - timedelta(minutes=1))
        call("POST", f"{url}restore/")
        purge_at = call("DELETE", url).json()["purge_at"]
        jobs.run_due()
        assert Field.objects.exists()
        waiting = Job.objects.get(kind="items.purge_field", state="queued")
        assert waiting.run_at.isoformat().replace("+00:00", "Z") == purge_at


@pytest.mark.feature("audit")
def test_the_log_has_the_keys_that_changed_and_no_text(web):
    field = define(web.huda, web.place, "MARKER name", type="dropdown", options=[{"label": both("MARKER option")}])
    change(
        web.huda,
        field,
        name=both("MARKER new"),
        help=both("MARKER help"),
        default=field["options"][0]["id"],
        required=False,
        view_roles=[str(roles.builtin("editor").id)],
    )
    change(web.huda, field, name=both("MARKER new"))
    change(web.huda, field, type="labels")
    call, url = caller(web.huda), f"fields/{field['id']}/"
    call("DELETE", url)
    call("POST", f"{url}restore/")
    entries = AuditEntry.objects.filter(target_id=field["id"]).order_by("at")
    assert [(entry.action, entry.after) for entry in entries] == [
        ("field.created", None),
        ("field.changed", {"parts": ["name", "help", "default", "view_roles"]}),
        ("field.changed", {"parts": ["field_type", "default"]}),
        ("field.hidden", None),
        ("field.restored", None),
    ]
    for entry in entries:
        assert (entry.project_id, entry.actor_id, entry.target_type) == (web.project.id, web.huda.id, "field")
        assert "MARKER" not in json.dumps([entry.before, entry.after, entry.target_ref, entry.reason])
        assert i18n.t(f"audit.action.{entry.action}", "ar")
    for part in definitions._state(Field.objects.get(id=field["id"])):
        assert i18n.t(f"audit.key.{part}", "en")


def test_a_role_that_limits_a_field_cannot_be_deleted(web):
    """Without its last role the field would be open to everyone."""
    with changes.automatic():
        role = Role.objects.create(name_en="Payroll", permissions=["project.read"], tier=5)
    define(web.huda, web.place, view_roles=[str(role.id)])
    with changes.automatic(), pytest.raises(Exception, match="protected foreign keys"):
        role.delete()
