# SPDX-License-Identifier: AGPL-3.0-only

from datetime import date
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from orgdesk.core import i18n
from orgdesk.core.errors import Conflict, NotFound
from orgdesk.items import fields
from orgdesk.items.field_models import Field, FieldOption, ItemType
from orgdesk.org import changes, departments
from plane.db.models import IssueType, Project

ICON = {"in_use": "icon", "icon": {"name": "laptop", "color": "#6d7b8a"}}
pytestmark = pytest.mark.unit

OPTION, OTHER = "6f0c2a52-0000-4000-8000-000000000001", "6f0c2a52-0000-4000-8000-000000000002"


@pytest.mark.fr("FR-08.4")
class TestClean:
    @pytest.mark.parametrize(
        "field_type, raw, value",
        [
            ("text", "x" * 255, "x" * 255),
            ("long_text", "x" * 10_000, "x" * 10_000),
            ("number", "1850.5", Decimal("1850.5")),
            ("number", 0, Decimal(0)),
            ("number", "1e3", Decimal(1000)),
            ("number", "-99999999999999.999999", Decimal("-99999999999999.999999")),
            ("date", "2028-02-29", date(2028, 2, 29)),
            ("dropdown", OPTION, OPTION),
            ("checkbox", True, True),
            ("checkbox", False, False),
        ],
    )
    def test_good(self, field_type, raw, value):
        assert fields.clean(field_type, raw, [OPTION]) == value

    @pytest.mark.parametrize(
        "field_type, raw, code",
        [
            ("text", "x" * 256, "too_long"),
            ("long_text", "x" * 10_001, "too_long"),
            ("text", ["x"], "unsupported_type"),
            ("text", "a\x00b", "unsupported_type"),
            ("number", "many", "not_a_number"),
            ("number", True, "not_a_number"),
            ("number", "NaN", "not_a_number"),
            ("number", "1e14", "not_a_number"),
            ("number", "0.1234567", "not_a_number"),
            ("date", "2027-02-31", "not_a_date"),
            ("date", "31.01.2027", "not_a_date"),
            ("date", "20270131", "not_a_date"),
            ("date", 20270131, "not_a_date"),
            ("dropdown", OTHER, "unknown_option"),
            ("dropdown", [OPTION], "unknown_option"),
            ("checkbox", "yes", "not_a_checkbox"),
            ("checkbox", 1, "not_a_checkbox"),
            ("money", "5", "unsupported_type"),
        ],
    )
    def test_bad(self, field_type, raw, code):
        with pytest.raises(fields.Bad) as refused:
            fields.clean(field_type, raw, [OPTION])
        assert refused.value.code == code
        assert i18n.t(f"fields.errors.{code}", "ar")

    @pytest.mark.parametrize("field_type", fields.BASIC_TYPES)
    @pytest.mark.parametrize("raw", ["", None])
    def test_empty(self, field_type, raw):
        assert fields.clean(field_type, raw) is None


@pytest.fixture
def it(workspace):
    with changes.change(workspace.owner) as ch:
        return departments.create(ch, code="IT", name_en="IT")


@pytest.fixture
def laptop(it):
    return fields.create_type(it, "New laptop", "حاسوب جديد", ICON)


def question(label, field_type="text", options=(), **kw):
    return {
        "key": label,
        "field_id": None,
        "type": field_type,
        "label": {"en": label, "ar": ""},
        "help": {"en": "", "ar": ""},
        "required": False,
        "options": [{"id": None, "label": {"en": option, "ar": ""}} for option in options],
        **kw,
    }


@pytest.mark.django_db
@pytest.mark.fr("FR-09.1")
def test_a_type_has_a_row_in_planes_table(it, laptop):
    laptop.refresh_from_db()
    assert (laptop.category, laptop.department, laptop.project) == ("request", it, None)
    assert (laptop.issue_type.name, laptop.issue_type.logo_props) == ("New laptop", ICON)
    assert fields.create_type(it, "", "إجازة", ICON).issue_type.name == "إجازة"


@pytest.mark.django_db
def test_what_the_database_refuses(workspace, it, laptop):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)

    def make_type(**place):
        issue_type = IssueType.objects.create(workspace=workspace, name="x")
        return ItemType.objects.create(issue_type=issue_type, category="task", **{"name_en": "x", **place})

    for make, row in [
        (make_type, {"project": project, "department": it}),
        (make_type, {}),
        (make_type, {"project": project, "name_en": ""}),
        (Field.objects.create, {"type": "text", "scope_type": "organization", "project": project}),
        (Field.objects.create, {"type": "text", "scope_type": "department"}),
        (Field.objects.create, {"type": "text", "scope_type": "type", "item_type": laptop, "department": it}),
    ]:
        with pytest.raises(IntegrityError), transaction.atomic():
            make(**row)
    make_type(project=project)
    Field.objects.create(type="text", scope_type="project", project=project)


@pytest.mark.django_db
@pytest.mark.fr("FR-08.2")
class TestSyncQuestions:
    def test_a_new_question_gets_a_field(self, laptop):
        asked = [question("Reason", required=True), question("Size", "dropdown", ["Small", "Large"])]
        reason, size = synced = fields.sync_questions(laptop, asked)
        assert [each["key"] for each in synced] == ["Reason", "Size"]
        field = Field.objects.get(id=reason["field_id"])
        assert (field.scope_type, field.item_type, field.type) == ("type", laptop, "text")
        assert (field.name_en, field.required) == ("Reason", True)
        options = FieldOption.objects.filter(field=size["field_id"]).order_by("position")
        assert [str(option.id) for option in options] == [option["id"] for option in size["options"]]
        assert [option.name_en for option in options] == ["Small", "Large"]
        assert fields.sync_questions(laptop, synced) == synced
        assert (Field.objects.count(), FieldOption.objects.count()) == (2, 2)

    @pytest.mark.fr("FR-08.6")
    def test_a_new_label_renames(self, laptop):
        [size] = fields.sync_questions(laptop, [question("Size", "dropdown", ["Small"])])
        size["label"], size["options"][0]["label"] = {"en": "Screen", "ar": "الشاشة"}, {"en": "13 inch", "ar": ""}
        fields.sync_questions(laptop, [size])
        field = Field.objects.get()
        assert (field.name_en, field.name_ar, field.options.get().name_en) == ("Screen", "الشاشة", "13 inch")

    def test_a_question_without_a_label_can_be_saved(self, laptop):
        fields.sync_questions(laptop, [question("", "dropdown", [""])])
        assert FieldOption.objects.filter(field__item_type=laptop).count() == 1

    def test_an_option_that_left_is_archived_and_can_return(self, laptop):
        [size] = fields.sync_questions(laptop, [question("Size", "dropdown", ["Small", "Large"])])
        small, large = size["options"]
        fields.sync_questions(laptop, [{**size, "options": [large]}])
        assert dict(FieldOption.objects.values_list("name_en", "archived")) == {"Small": True, "Large": False}
        fields.sync_questions(laptop, [size])
        assert not FieldOption.objects.filter(archived=True).exists()

    def test_a_question_that_left_keeps_its_field(self, laptop):
        [size] = fields.sync_questions(laptop, [question("Size", "dropdown", ["Small"])])
        assert fields.sync_questions(laptop, []) == []
        assert not FieldOption.objects.get(field=size["field_id"]).archived

    def test_the_type_of_a_field_is_fixed(self, laptop):
        [reason] = fields.sync_questions(laptop, [question("Reason")])
        with pytest.raises(Conflict) as refused:
            fields.sync_questions(laptop, [question("New"), {**reason, "type": "number"}])
        assert refused.value.code == "field_type_fixed"
        assert i18n.t(refused.value.message_key, "en")
        assert Field.objects.count() == 1

    def test_rows_of_another_type_do_not_exist_here(self, it, laptop):
        [theirs] = fields.sync_questions(laptop, [question("Size", "dropdown", ["Small"])])
        leave = fields.create_type(it, "Leave", "", ICON)
        own = question("Days", "dropdown", options=["One"])
        for asked in [theirs, {**own, "options": theirs["options"]}, {**own, "field_id": OTHER}]:
            with pytest.raises(NotFound):
                fields.sync_questions(leave, [asked])
        assert not Field.objects.filter(item_type=leave).exists()
