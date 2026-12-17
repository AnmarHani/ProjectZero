# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from pathlib import Path

import pytest
from django.db import IntegrityError, transaction

import orgdesk
from orgdesk.core import i18n
from orgdesk.core.errors import Invalid
from orgdesk.items import fields, values
from orgdesk.items.field_models import Field, FieldOption, Value
from orgdesk.org import changes, departments
from orgdesk.tests.unit.test_fields import question
from plane.db.models import Issue, Project

ICON = {"in_use": "icon", "icon": {"name": "laptop", "color": "#6d7b8a"}}
pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-08.4")]


@pytest.fixture
def project(workspace):
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


@pytest.fixture
def item(project):
    return Issue.objects.create(name="New laptop", project=project)


@pytest.fixture
def laptop(workspace):
    with changes.change(workspace.owner) as ch:
        it = departments.create(ch, code="IT", name_en="IT")
    return fields.create_type(it, "New laptop", "", ICON)


@pytest.fixture
def form(laptop):
    """One question of each type; the reason is required."""
    return fields.sync_questions(
        laptop,
        [
            question("Reason", "text", required=True),
            question("Details", "long_text"),
            question("Price", "number"),
            question("Needed by", "date"),
            question("Size", "dropdown", ["Small", "Large"]),
            question("Urgent", "checkbox"),
        ],
    )


def ids(form):
    return [each["field_id"] for each in form]


def refused(item, answers, form, **kw):
    with pytest.raises(Invalid) as error:
        values.set(item.id, answers, form, **{"check_required": False, **kw})
    assert error.value.code == "invalid_answers"
    assert i18n.t(error.value.message_key, "en", **error.value.details)
    return error.value.details["fields"]


def test_what_is_saved_is_read(item, form, django_assert_num_queries):
    small = form[4]["options"][0]["id"]
    answers = dict(zip(ids(form), ["Broken", "It\nfell", "1e3", "2027-01-31", small, False]))
    values.set(item.id, answers, form, check_required=True)
    empty = uuid.uuid4()
    with django_assert_num_queries(1):
        found = values.read([item.id, empty])
    assert found == {item.id: {**answers, ids(form)[2]: "1000"}, empty: {}}


@pytest.mark.parametrize("raw, shown", [("12.50", "12.5"), (0, "0"), ("-0.000001", "-0.000001"), (100, "100")])
def test_a_number_is_read_without_trailing_zeros(item, form, raw, shown):
    price = ids(form)[2]
    values.set(item.id, {price: raw}, form, check_required=False)
    assert values.read([item.id])[item.id] == {price: shown}


def test_a_second_save_replaces(item, form):
    reason, details, price, *_ = ids(form)
    values.set(item.id, {reason: "Broken", details: "It fell", price: 5}, form, check_required=False)
    values.set(item.id, {reason: "Lost", details: ""}, form, check_required=False)
    assert values.read([item.id])[item.id] == {reason: "Lost", price: "5"}
    assert Value.objects.count() == 2


def test_a_required_question(item, form):
    reason, details, *_ = ids(form)
    values.set(item.id, {details: "x", reason: None}, form, check_required=False)
    assert refused(item, {}, form, check_required=True) == {reason: "required"}
    values.set(item.id, {reason: "Broken"}, form, check_required=False)
    values.set(item.id, {details: "y"}, form, check_required=True)
    assert refused(item, {reason: ""}, form, check_required=True) == {reason: "required"}


def test_a_required_checkbox_must_be_ticked(item, laptop):
    form = fields.sync_questions(laptop, [question("I have read the rules", "checkbox", required=True)])
    [rules] = ids(form)
    assert refused(item, {rules: False}, form, check_required=True) == {rules: "required"}
    values.set(item.id, {rules: False}, form, check_required=False)
    assert refused(item, {}, form, check_required=True) == {rules: "required"}
    values.set(item.id, {rules: True}, form, check_required=True)
    values.set(item.id, {}, form, check_required=True)


def test_all_errors_come_together_and_nothing_is_saved(item, form):
    reason, details, price, needed_by, size, urgent = ids(form)
    answers = {details: "fine", price: "much", needed_by: "2027-02-31", size: reason, urgent: "yes"}
    assert refused(item, answers, form, check_required=True) == {
        reason: "required",
        price: "not_a_number",
        needed_by: "not_a_date",
        size: "unknown_option",
        urgent: "not_a_checkbox",
    }
    assert values.read([item.id]) == {item.id: {}}


def test_an_answer_to_another_form_is_left_out(item, form):
    values.set(item.id, {ids(form)[0]: "Broken"}, form[1:], check_required=False)
    assert values.read([item.id]) == {item.id: {}}


def test_an_option_that_left_the_draft_is_still_in_the_published_form(laptop, item, form):
    size = form[4]
    small, large = size["options"]
    draft = fields.sync_questions(laptop, [{**size, "options": [large]}])
    answer = {size["field_id"]: small["id"]}
    values.set(item.id, answer, form, check_required=False)
    assert values.read([item.id])[item.id] == answer
    assert refused(item, answer, draft) == {size["field_id"]: "unknown_option"}


def test_an_option_of_another_question_is_refused(laptop, item, form):
    [colour] = fields.sync_questions(laptop, [question("Colour", "dropdown", ["Black"])])
    answer = {form[4]["field_id"]: colour["options"][0]["id"]}
    assert refused(item, answer, [*form, colour]) == {form[4]["field_id"]: "unknown_option"}


def test_what_the_database_refuses(item, form):
    reason = ids(form)[0]
    for owners in [{"issue": item, "client_id": uuid.uuid4()}, {}]:
        with pytest.raises(IntegrityError), transaction.atomic():
            Value(field_id=reason, value_text="x", **owners).save()
    for owner in [{"issue": item}, {"client_id": uuid.uuid4()}]:
        Value(field_id=reason, **owner).save()
        with pytest.raises(IntegrityError), transaction.atomic():
            Value(field_id=reason, **owner).save()


def test_a_project_is_deleted_with_its_fields_and_values(project, item):
    """Plane deletes old projects at night. An error there would stop everything it deletes after them."""
    field = Field.objects.create(scope_type="project", project=project, type="dropdown", name_en="Size")
    Value(field=field, issue=item, value_option=FieldOption.objects.create(field=field, name_en="Small")).save()
    Project.all_objects.filter(id=project.id).delete()
    assert not Field.objects.exists() and not Value.objects.exists()


def test_one_module_reads_and_writes_values():
    ours = Path(orgdesk.__file__).parent
    files = [path.relative_to(ours) for path in ours.rglob("*.py") if "Value.objects" in path.read_text()]
    assert [str(path) for path in files if path.parts[0] != "tests"] == ["items/values.py"]
