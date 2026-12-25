# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from pathlib import Path

import pytest
from django.db import IntegrityError, transaction
from django.db.models import Exists

import projectzero
from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.items import fields, values
from projectzero.items.field_models import Field, FieldOption, Value
from projectzero.org import changes, departments
from projectzero.tests.unit.test_fields import question
from plane.db.models import FileAsset, Issue, Project

ICON = {"in_use": "icon", "icon": {"name": "laptop", "color": "#6d7b8a"}}
pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("custom_fields")]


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


@pytest.fixture
def field(project):
    """A field of the project as `set` gets it: `field("money", config={"currency": "JPY"})`."""

    def make(type, options=(), config=None):
        row = Field.objects.create(scope_type="project", project=project, type=type, name_en=type, config=config or {})
        made = [FieldOption.objects.create(field=row, name_en=name, position=at) for at, name in enumerate(options)]
        return {
            "field_id": str(row.id),
            "type": type,
            "required": False,
            "options": [{"id": str(option.id)} for option in made],
            "config": row.config,
        }

    return make


def save(item, *pairs, **kw):
    """`save(item, (field, raw), …)`: gives back what is read afterwards, in the same order."""
    asked = [question for question, _ in pairs]
    answers = {question["field_id"]: raw for question, raw in pairs}
    values.set(item.id, answers, asked, **{"check_required": False, **kw})
    found = values.read([item.id])[item.id]
    return [found.get(question["field_id"]) for question in asked]


@pytest.mark.feature("custom_fields")
def test_every_other_type_is_read_as_it_was_written(item, field, make_user, laptop):
    sara, other = make_user("sara@example.com"), Issue.objects.create(name="Desk", project=item.project)
    adam, file, second = make_user("adam@example.com"), attachment(item), attachment(item)
    pairs = [
        (field("money"), "1200.50", "1200.50"),
        (field("money"), 1200.5, "1200.50"),
        (field("money", config={"currency": "JPY"}), 1200, "1200"),
        (field("money", config={"currency": "KWD"}), "10.005", "10.005"),
        (field("money", config={"currency": "USD"}), "99999999999999.99", "99999999999999.99"),
        (field("datetime"), "2027-01-31T09:30:00+03:00", "2027-01-31T06:30:00Z"),
        (field("rating"), 4, 4),
        (field("progress"), "80", 80),
        (field("link"), "https://example.com", "https://example.com"),
        (field("person"), str(sara.id), str(sara.id)),
        (field("relation"), str(other.id), str(other.id)),
        (field("file"), str(file.id), str(file.id)),
        (field("files"), [str(second.id), str(file.id)], [str(second.id), str(file.id)]),
        (field("people"), [str(sara.id), str(adam.id)], [str(sara.id), str(adam.id)]),
        (field("department"), str(laptop.department_id), str(laptop.department_id)),
        (field("email"), "sara@example.com", "sara@example.com"),
        (field("phone"), "+962 6 500 0000", "+962 6 500 0000"),
    ]
    assert save(item, *(pair[:2] for pair in pairs)) == [shown for *_, shown in pairs]
    assert save(item, *((question, None) for question, *_ in pairs)) == [None] * len(pairs)
    assert not Value.objects.exists()


def attachment(item, **kw):
    given = {"entity_type": "ISSUE_ATTACHMENT", "is_uploaded": True, "asset": "x", "project": item.project, **kw}
    return FileAsset.objects.create(issue=item, workspace=item.workspace, **given)


def test_a_number_that_became_money_is_not_rounded(item, field):
    price = field("number")
    save(item, (price, "10.005"))
    Field.objects.filter(id=price["field_id"]).update(type="money", config={"currency": "USD"})
    assert values.read([item.id])[item.id] == {price["field_id"]: "10.005"}


@pytest.mark.feature("custom_fields")
def test_labels(item, field):
    labels = field("labels", ["Red", "Green", "Blue"])
    red, green, blue = (option["id"] for option in labels["options"])
    assert save(item, (labels, [blue, red, green])) == [[red, green, blue]]
    assert save(item, (labels, [green, green])) == [[green]]
    assert Value.objects.count() == 1
    assert save(item, (labels, [blue, green])) == [[green, blue]]
    FieldOption.objects.filter(id=green).update(name_en="Lime")
    assert values.read([item.id])[item.id] == {labels["field_id"]: [green, blue]}

    # Archived: no longer on offer, and still read where it was chosen.
    left = {**labels, "options": [{"id": red}, {"id": blue}]}
    assert refused(item, {labels["field_id"]: [green]}, [left]) == {labels["field_id"]: "unknown_option"}
    assert values.read([item.id])[item.id] == {labels["field_id"]: [green, blue]}
    assert save(item, (labels, [])) == [None]


def test_required_labels(item, field):
    labels = {**field("labels", ["Red"]), "required": True}
    id = labels["field_id"]
    assert refused(item, {id: []}, [labels], check_required=True) == {id: "required"}
    save(item, (labels, [labels["options"][0]["id"]]), check_required=True)
    values.set(item.id, {}, [labels], check_required=True)
    assert refused(item, {id: None}, [labels], check_required=True) == {id: "required"}


def test_people_items_and_files_that_are_not_there(workspace, item, field, make_user):
    elsewhere = Issue.objects.create(name="Other", project=item.project)
    gone = Issue.objects.create(name="Gone", project=item.project)
    Issue.objects.filter(id=gone.id).delete()
    files = [
        attachment(elsewhere),
        attachment(item, is_uploaded=False),
        attachment(item, is_deleted=True),
        attachment(item, entity_type="ISSUE_DESCRIPTION"),
    ]
    made_up = uuid.uuid4()
    wrong = {
        "unknown_person": ("person", [make_user("left@example.com", is_active=False).id, made_up]),
        "unknown_item": ("relation", [gone.id, made_up]),
        "unknown_file": ("file", [*(file.id for file in files), made_up]),
        "unknown_department": ("department", [made_up]),
    }
    expected, asked, answers = {}, [], {}
    for code, (type, ids) in wrong.items():
        for id in ids:
            asked.append(field(type))
            answers[asked[-1]["field_id"]] = str(id)
            expected[asked[-1]["field_id"]] = code
    # Of several, one that is not there is enough.
    several = {"people": (make_user("in@example.com"), "unknown_person"), "files": (attachment(item), "unknown_file")}
    for type, (there, code) in several.items():
        asked.append(field(type))
        answers[asked[-1]["field_id"]] = [str(there.id), str(made_up)]
        expected[asked[-1]["field_id"]] = code
    assert refused(item, answers, asked) == expected


def test_only_the_fields_that_are_asked_for_are_read(item, field):
    shown, hidden = field("text"), field("text")
    save(item, (shown, "a"), (hidden, "b"))
    assert values.read([item.id], field_ids=[shown["field_id"]]) == {item.id: {shown["field_id"]: "a"}}
    assert values.read([item.id], field_ids=[]) == {item.id: {}}


def test_who_waits_for_a_save_is_told_once(item, field, monkeypatch):
    heard = []
    monkeypatch.setattr(values, "_on_set", [])
    values.on_set(lambda issue_id, field_ids: heard.append((issue_id, field_ids, values.read([issue_id])[issue_id])))
    number, text = field("number"), field("text")
    ids = [number["field_id"], text["field_id"]]
    save(item, (number, 1), (text, "x"))
    assert heard == [(item.id, ids, dict(zip(ids, ["1", "x"])))]
    refused(item, {ids[0]: "many", ids[1]: "y"}, [number, text])
    assert len(heard) == 1


def test_items_with_a_value_are_counted_and_found(item, field):
    labels, empty = field("labels", ["Red", "Green"]), field("text")
    red, green = (option["id"] for option in labels["options"])
    other = Issue.objects.create(name="Other", project=item.project)
    save(item, (labels, [red, green]))
    save(other, (labels, [red]))
    assert (values.count_items(labels["field_id"]), values.count_items(empty["field_id"])) == (2, 0)

    rows = values.for_outer(labels["field_id"]).filter(value_option=green)
    assert [found.id for found in Issue.objects.filter(Exists(rows))] == [item.id]
    children = Issue.objects.filter(Exists(values.for_outer(labels["field_id"], outer="parent")))
    assert not children.exists()
    Issue.objects.filter(id=other.id).delete()
    assert values.count_items(labels["field_id"]) == 1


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
    ours = Path(projectzero.__file__).parent
    files = [path.relative_to(ours) for path in ours.rglob("*.py") if "Value.objects" in path.read_text()]
    found = sorted(str(path) for path in files if path.parts[0] != "tests")
    # The seed of the load test writes made-up values in bulk, only in its own projects.
    assert found == ["items/load_seed.py", "items/values.py"]
