# SPDX-License-Identifier: AGPL-3.0-only

"""Every type of question: asked in a form, answered, read on the request, and as a column of a list of work items."""

import csv
import io

import pytest

from projectzero.core.models import OrgSettings
from projectzero.items import values
from projectzero.items.field_models import Field
from projectzero.org import changes, departments
from projectzero.req import service, types
from projectzero.tests.desk import (  # noqa: F401
    both,
    caller,
    desk,
    draft,
    field_ids,
    person,
    publish,
    question,
    refusal,
)
from projectzero.tests.give import give
from projectzero.tests.storage import storage, upload  # noqa: F401
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("request_types")]

NEW = ("money", "datetime", "labels", "rating", "person", "people", "department", "email", "phone", "link")


@pytest.fixture
def trip(desk):  # noqa: F811
    """A type that asks one question of each new type, and for files."""
    screens = [both("13 inch", "13 بوصة"), both("15 inch", "15 بوصة")]
    asked = [question(type, both(type), screens if type == "labels" else ()) for type in (*NEW, "file", "files")]
    asked[0]["config"] = {"currency": "KWD"}
    return publish(desk.mona, desk.it, form=draft(*asked), resolvers=[person(desk.omar)])


@pytest.fixture
def hidden(workspace):
    """A department that nobody knows of but who runs the organization."""
    with changes.change(workspace.owner) as ch:
        return departments.create(ch, code="MA", name_en="Mergers")


def items(user, request):
    [section] = caller(user)("GET", f"requests/{request.pk}/").json()["pz"]["answers"]
    return {each["type"]: each for each in section["items"]}


def test_from_the_form_to_the_request(desk, trip, storage):  # noqa: F811
    request, ids = service.create_draft(desk.sara, trip.id, "Trip"), field_ids(trip)
    [labels] = [each for each in types.questions_of(types.definition(trip)) if each["type"] == "labels"]
    file = upload(caller(desk.sara), storage, request, field_id=ids["files"]).json()
    given = {
        "money": "1200.5",
        "datetime": "2027-01-31T09:30:00+03:00",
        "labels": [option["id"] for option in labels["options"]],
        "rating": 4,
        "person": str(desk.omar.id),
        "people": [str(desk.omar.id), str(desk.mona.id)],
        "department": str(desk.it.id),
        "email": "sara@example.com",
        "phone": "٠٦ ٥٠٠ ٠٠٠٠",
        "link": "https://example.com",
        "files": [file["id"]],
    }
    change = {"answers": {ids[type]: value for type, value in given.items()}}
    saved = caller(desk.sara)("PATCH", f"requests/{request.pk}/", change)
    assert saved.status_code == 200, saved.content
    assert caller(desk.sara)("POST", f"requests/{request.pk}/submit/").status_code == 200

    shown = items(desk.omar, request)
    assert {type: shown[type]["display"] for type in NEW} == {
        "money": "1200.500",
        "datetime": "2027-01-31T06:30:00Z",
        "labels": "13 inch, 15 inch",
        "rating": 4,
        "person": "Omar",
        "people": "Omar, Mona",
        "department": "IT",
        "email": "sara@example.com",
        "phone": "06 500 0000",
        "link": "https://example.com",
    }
    assert shown["money"]["config"] == {"currency": "KWD"}
    assert (shown["files"]["files"], shown["file"]["files"]) == ([file], [])
    desk.omar.profile.language = "ar"
    desk.omar.profile.save()
    assert items(desk.omar, request)["labels"]["display"] == "13 بوصة، 15 بوصة"


def test_an_amount_has_the_currency_of_the_organization_unless_the_form_says_another(desk):  # noqa: F811
    OrgSettings.objects.update_or_create(defaults={"currency": "JOD"})
    type = publish(desk.mona, desk.it, form=draft(question("money", both("Price"))))
    [price] = types.questions_of(types.definition(type))
    assert price["config"] == {"currency": "JOD"}
    assert Field.objects.get(id=price["field_id"]).config == {"currency": "JOD"}
    [question_in_form] = caller(desk.sara)("GET", f"portal/types/{type.id}/").json()["form"]["sections"][0]["questions"]
    assert question_in_form["config"] == {"currency": "JOD"}


def test_several_choices_need_options_too(desk):  # noqa: F811
    form = draft(question("labels", both("Screens")))
    call, address = caller(desk.mona), f"request-types/{publish(desk.mona, desk.it).id}/"
    assert call("PATCH", address, {"draft": form}).status_code == 200
    refused = call("POST", f"{address}publish/", {})
    assert refused.status_code == 422, refused.content
    assert refused.json()["details"]["problems"] == [{"code": "dropdown_without_options", "key": "key of labels"}]


@pytest.mark.feature("security")
class TestDepartments:
    """Their names are not for everybody."""

    def offered(self, user):
        return [each["label"] for each in caller(user)("GET", "portal/departments/").json()["results"]]

    def test_only_those_that_a_person_knows_are_offered(self, desk, hidden, make_user, workspace):  # noqa: F811
        assert self.offered(desk.sara) == ["IT"], "she may send it a request"
        newcomer = make_user("new@example.com")
        give(workspace.owner, "manager", {"department": hidden.id})
        with changes.change(workspace.owner) as ch:
            departments.add_member(ch, hidden, newcomer)
        assert self.offered(newcomer) == ["IT", "Mergers"]

    def test_another_is_refused_like_one_that_never_was(self, desk, trip, hidden):  # noqa: F811
        request, field_id = service.create_draft(desk.sara, trip.id, "Trip"), field_ids(trip)["department"]
        never = "6f0c2a52-0000-4000-8000-000000000001"
        refused = [
            caller(desk.sara)("PATCH", f"requests/{request.pk}/", {"answers": {field_id: str(id)}})
            for id in (hidden.id, never)
        ]
        assert refused[0].status_code == 422
        assert refused[0].json()["details"] == {"fields": {field_id: "unknown_department"}}
        assert refused[0].content == refused[1].content

    def test_also_as_the_value_of_a_field(self, desk, hidden, workspace):  # noqa: F811
        project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
        give(desk.sara, "editor", {"project": project.id})
        item = Issue.objects.create(name="Laptop", project=project)
        field = Field.objects.create(scope_type="project", project=project, type="department", name_en="For")
        call, address = caller(desk.sara), f"items/{item.id}/values/"
        refused = call("PUT", address, {str(field.id): str(hidden.id)})
        assert refusal(refused) == (422, "invalid_answers")
        assert refused.json()["details"] == {"fields": {str(field.id): "unknown_department"}}
        saved = call("PUT", address, {str(field.id): str(desk.it.id)})
        assert saved.json()["values"] == {str(field.id): {"id": str(desk.it.id), "name": "IT"}}


@pytest.mark.feature("custom_fields")
def test_in_a_list_and_its_export(desk, workspace, client):  # noqa: F811
    client.force_login(desk.sara)
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    give(desk.sara, "editor", {"project": project.id})
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="HR")
    first, second = (Issue.objects.create(name=name, project=project) for name in ("First", "Second"))
    given = {
        "people": ([str(desk.sara.id)], [str(desk.omar.id), str(desk.mona.id)]),
        "department": (str(desk.it.id), str(hr.id)),
        "email": ("sara@example.com", "Omar@example.com"),
        "phone": ("500", "06 500 0000"),
    }
    shown = {
        "people": ("Sara", "Omar, Mona"),
        "department": ("IT", "HR"),
        "email": ("sara@example.com", "Omar@example.com"),
        "phone": ("500", "06 500 0000"),
    }
    fields = {}
    for type, answers in given.items():
        field = fields[type] = Field.objects.create(scope_type="project", project=project, type=type, name_en=type)
        asked = {"field_id": str(field.id), "type": type, "required": False, "options": []}
        for item, raw in zip((first, second), answers):
            values.set(item.id, {str(field.id): raw}, [asked], check_required=False)
        for order, expected in (("", ["Second", "First"]), ("-", ["First", "Second"])):
            query = f"order_by={order}customproperty_{field.id}"
            listed = client.get(f"/api/workspaces/northwind/projects/{project.id}/issues/?{query}")
            assert [row["name"] for row in listed.json()["results"]] == expected, (type, order)

    columns = [f"customproperty_{fields[type].id}" for type in shown]
    params = {"order_by": "sequence_id"}
    body = {"project": str(project.id), "format": "csv", "columns": columns, "params": params}
    answer = caller(desk.sara)("POST", "exports/work-items/", body)
    assert answer.status_code == 200, answer.content
    rows = list(csv.reader(io.StringIO(answer.content.decode("utf-8")[1:])))
    assert [row[2:] for row in rows[1:]] == [[*column] for column in zip(*shown.values())]
