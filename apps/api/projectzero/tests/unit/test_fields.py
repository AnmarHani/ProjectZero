# SPDX-License-Identifier: AGPL-3.0-only

from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import product
from uuid import UUID

import pytest
from django.db import IntegrityError, transaction

from projectzero.core import i18n
from projectzero.core.errors import Conflict, NotFound
from projectzero.items import fields, money, values
from projectzero.items.field_models import Field, FieldOption, ItemType
from projectzero.org import changes, departments
from plane.db.models import IssueType, Project

ICON = {"in_use": "icon", "icon": {"name": "laptop", "color": "#6d7b8a"}}
pytestmark = pytest.mark.unit

OPTION, OTHER = "6f0c2a52-0000-4000-8000-000000000001", "6f0c2a52-0000-4000-8000-000000000002"
MANY = [f"6f0c2a52-0000-4000-8000-0000000001{number:02}" for number in range(21)]


@pytest.mark.feature("custom_fields")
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
            ("rating", 1, 1),
            ("rating", "5", 5),
            ("progress", 0, 0),
            ("progress", 100, 100),
            ("datetime", "2027-01-31T09:30:00+03:00", datetime(2027, 1, 31, 6, 30, tzinfo=UTC)),
            ("datetime", "2027-01-31T23:30-05:00", datetime(2027, 2, 1, 4, 30, tzinfo=UTC)),
            ("datetime", "2027-01-31T06:30:00.000Z", datetime(2027, 1, 31, 6, 30, tzinfo=UTC)),
            ("link", " https://example.com/a?b=c#d\n", "https://example.com/a?b=c#d"),
            ("link", "http://wiki/صفحة", "http://wiki/صفحة"),
            ("link", "https://" + "x" * 1992, "https://" + "x" * 1992),
            *((each, OPTION, UUID(OPTION)) for each in ("person", "department", "file", "relation")),
            *((each, [OTHER, OPTION, OTHER], [UUID(OTHER), UUID(OPTION)]) for each in ("people", "files")),
            *((each, [], None) for each in ("people", "files")),
            ("email", " sara@example.com ", "sara@example.com"),
            ("phone", " +962 (0)6 500-0000 ", "+962 (0)6 500-0000"),
            ("phone", "06/5000000 ext. 12", "06/5000000 ext. 12"),
            ("phone", "٠٦ ٥٠٠ ٠٠٠٠", "06 500 0000"),
            ("phone", "911", "911"),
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
            ("formula", "5", "computed"),
            ("spreadsheet", "5", "unsupported_type"),
            *(("rating", raw, "not_a_rating") for raw in (0, 6, 3.5, "many", True, [4])),
            *(("progress", raw, "not_a_percentage") for raw in (-1, 101, 0.5, "80%")),
            *(
                ("datetime", raw, "not_a_datetime")
                for raw in (
                    "2027-01-31T09:30:00",
                    "2027-01-31",
                    "2027-02-30T09:30:00Z",
                    "0001-01-01T00:00:00+03:00",
                    "tomorrow",
                    1801377000,
                )
            ),
            *(
                ("link", raw, "not_a_link")
                for raw in (
                    "javascript:alert(1)",
                    "http\u017f://example.com",
                    "ftp://x",
                    "example.com",
                    "https://",
                    "https:///path",
                    "https://a b",
                    "https://a\x00b",
                    "https://example.com/\u202egpj.exe",
                    "https://" + "x" * 1993,
                    ["https://example.com"],
                )
            ),
            *(
                (each, raw, "not_an_id")
                for each in ("person", "department", "file", "relation")
                for raw in ("sara", 7, [OPTION])
            ),
            *((each, raw, "not_an_id") for each in ("people", "files") for raw in (OPTION, [OPTION, "sara"], [7])),
            *((each, MANY, "too_many_values") for each in ("people", "files")),
            *(("email", raw, "not_an_email") for raw in ("sara", "sara@", "a b@example.com", 7, ["a@example.com"])),
            *(("phone", raw, "not_a_phone") for raw in ("12", "1" * 21, "call me", "+", "06 500\n0000", 65000000)),
        ],
    )
    def test_bad(self, field_type, raw, code):
        with pytest.raises(fields.Bad) as refused:
            fields.clean(field_type, raw, [OPTION])
        assert refused.value.code == code
        assert i18n.t(f"fields.errors.{code}", "ar")

    @pytest.mark.parametrize("field_type", fields.ALL_TYPES)
    @pytest.mark.parametrize("raw", ["", None])
    def test_empty(self, field_type, raw):
        assert fields.clean(field_type, raw) is None

    @pytest.mark.parametrize(
        "currency, raw, stored",
        [
            ("USD", "1200.50", "1200.50"),
            ("USD", 1200.5, "1200.5"),
            ("USD", "-5", "-5"),
            ("USD", "99999999999999.99", "99999999999999.99"),
            ("USD", 9999999999999.99, "9999999999999.99"),
            (None, "0.01", "0.01"),
            ("KWD", "10.005", "10.005"),
            ("JPY", "10", "10"),
            ("JPY", 10.0, "10"),
        ],
    )
    def test_money_is_kept_as_typed(self, currency, raw, stored):
        assert fields.clean("money", raw, config={"currency": currency} if currency else None) == Decimal(stored)

    @pytest.mark.parametrize(
        "currency, raw, code",
        [
            ("USD", "10.005", "too_many_decimals"),
            ("USD", 10.005, "too_many_decimals"),
            (None, "10.005", "too_many_decimals"),
            ("KWD", "10.0005", "too_many_decimals"),
            ("JPY", "10.5", "too_many_decimals"),
            *(
                ("USD", raw, "not_money")
                for raw in ("1e3", "1,200.50", "$5", "NaN", "100000000000000", "5.", True, ["5"])
            ),
            # What is left of a number with sixteen digits is not what was typed.
            ("USD", 99999999999999.99, "not_money"),
            ("USD", float("inf"), "not_money"),
        ],
    )
    def test_money_is_refused_and_never_rounded(self, currency, raw, code):
        with pytest.raises(fields.Bad) as refused:
            fields.clean("money", raw, config={"currency": currency})
        assert refused.value.code == code
        assert i18n.t(f"fields.errors.{code}", "ar")

    def test_labels_are_kept_once_and_in_the_order_of_the_options(self):
        assert fields.clean("labels", [OTHER, OPTION, OTHER], [OPTION, OTHER]) == [OPTION, OTHER]
        assert fields.clean("labels", [], [OPTION]) is None
        assert fields.clean("labels", MANY[:20], MANY) == MANY[:20]
        for raw, code in [(MANY, "too_many_values"), ([OTHER], "unknown_option"), (OPTION, "unknown_option")]:
            with pytest.raises(fields.Bad) as refused:
                fields.clean("labels", raw, [OPTION] if raw == [OTHER] else MANY)
            assert refused.value.code == code
            assert i18n.t(f"fields.errors.{code}", "ar")


@pytest.mark.parametrize("currency, digits", [("JPY", 0), ("KWD", 3), ("USD", 2), ("SAR", 2), (None, 2)])
def test_decimals_of_a_currency(currency, digits):
    assert money.decimals(currency) == digits


def test_a_type_becomes_only_one_that_keeps_every_value():
    types = list(fields.ALL_TYPES)
    assert len(types) == len(Field.Type.choices) == 21
    assert {(old, new) for old, new in product(types, types) if old != new and fields.can_convert(old, new)} == {
        ("text", "long_text"),
        ("link", "text"),
        ("number", "money"),
        ("rating", "number"),
        ("progress", "number"),
        ("dropdown", "labels"),
        ("email", "text"),
        ("phone", "text"),
        ("person", "people"),
        ("file", "files"),
    }
    for old, new in fields.CONVERSIONS.items():
        assert values.COLUMNS[old] == values.COLUMNS[new]
    assert fields.can_convert("text", "text")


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
@pytest.mark.feature("request_types")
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
@pytest.mark.feature("custom_fields")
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

    @pytest.mark.feature("custom_fields")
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
