# SPDX-License-Identifier: AGPL-3.0-only

"""Item types, their fields, and what counts as a correct answer to each type of field."""

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from django.db import transaction
from django.db.models import Q
from rest_framework import serializers

from projectzero.core.errors import Conflict, NotFound
from projectzero.core.models import OrgSettings
from projectzero.items import money
from projectzero.items.field_models import Field, FieldOption, ItemType
from projectzero.org.workspace import the_workspace
from plane.db.models import IssueType

# What the form builder offers.
QUESTION_TYPES = (
    *("text", "long_text", "number", "money", "date", "datetime", "checkbox", "dropdown", "labels", "rating"),
    *("person", "people", "department", "email", "phone", "link", "file", "files"),
)
# Calculated from other fields, never typed in.
COMPUTED = ("formula",)
ALL_TYPES = (
    *QUESTION_TYPES,
    *("progress", "relation"),
    *COMPUTED,
)
# Those with several values on one item.
MULTI = ("labels", "people", "files")
MOST_VALUES = 20
# Of a field with several values, the type of each one.
ONE_OF = {"labels": "dropdown", "people": "person", "files": "file"}
# The type that a field can get while it holds values. Both keep them in the same column, so no value changes.
CONVERSIONS = {
    "text": "long_text",
    "link": "text",
    "email": "text",
    "phone": "text",
    "number": "money",
    "rating": "number",
    "progress": "number",
    "dropdown": "labels",
    "person": "people",
    "file": "files",
}

_TEXTS = {
    "text": serializers.CharField(max_length=255, trim_whitespace=False),
    "long_text": serializers.CharField(max_length=10_000, trim_whitespace=False),
}
_NUMBER = serializers.DecimalField(max_digits=20, decimal_places=6)
_AMOUNT = re.compile(r"-?\d{1,14}(?:\.(\d+))?")
# The server may be one inside the organization, such as http://wiki/page.
# Each letter is written out, because without regard to case "ſ" would pass for an "s".
_LINK = re.compile(r"[Hh][Tt][Tt][Pp][Ss]?://[^\s/?#]\S*")
_LONGEST_LINK = 2000
_EMAIL = serializers.EmailField(max_length=254)
# As people write them: +962 6 500 0000, (06) 500-0000 ext. 12.
_PHONE = re.compile(r"[+(]{0,2}[0-9][0-9 ().\-/]*(?:(?:ext\.?|x|#) ?[0-9]{1,6})?", re.IGNORECASE)
_DIGITS = range(3, 21)
# Arabic keyboards write ٠١٢٣٤٥٦٧٨٩.
_WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class Bad(ValueError):
    """The answer does not fit its field. The text for people is `fields.errors.<code>`."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def stored_type(field_type, config):
    """The type whose column holds the values: that of the field, or for a formula that of its result. An option that
    a formula gives is kept as its name. None for a formula that has no result type yet."""
    if field_type not in COMPUTED:
        return field_type
    kind = str((config or {}).get("result_type", "")).partition(":")[0]
    return {"checkbox": "checkbox", "date": "date", "datetime": "datetime", "money": "money", "number": "number"}.get(
        kind, "long_text" if kind == "text" else None
    )


def can_convert(old, new):
    """Whether a field of one type can become one of the other without losing a value."""
    return old == new or CONVERSIONS.get(old) == new


def clean(field_type, raw, option_ids=(), config=None):
    """The value to store, or None when there is no answer. `option_ids` are the options one may choose now, in their
    order. `config` is that of the field.

    Looks at the answer alone: whether a person, an item or a file exists is asked in `values.set`.
    """
    if field_type not in ALL_TYPES:
        raise Bad("unsupported_type")
    if raw is None or raw == "":
        return None
    if field_type in COMPUTED:
        raise Bad("computed")
    match field_type:
        case "number":
            return _number(raw, "not_a_number")
        case "money":
            return _money(raw, money.decimals((config or {}).get("currency")))
        case "rating":
            return _whole(raw, 1, 5, "not_a_rating")
        case "progress":
            return _whole(raw, 0, 100, "not_a_percentage")
        case "date":
            return _date(raw)
        case "datetime":
            return _datetime(raw)
        case "dropdown":
            if str(raw) not in map(str, option_ids):
                raise Bad("unknown_option")
            return str(raw)
        case "labels":
            return _options(raw, [str(id) for id in option_ids])
        case "checkbox":
            if not isinstance(raw, bool):
                raise Bad("not_a_checkbox")
            return raw
        case "link":
            return _link(raw)
        case "email":
            return _email(raw)
        case "phone":
            return _phone(raw)
        case "person" | "department" | "file" | "relation":
            return _id(raw)
        case "people" | "files":
            return _ids(raw)
        case _:
            try:
                return _TEXTS[field_type].run_validation(raw)
            except serializers.ValidationError as error:
                raise Bad("too_long" if "max_length" in error.get_codes() else "unsupported_type") from None


def _number(raw, code):
    try:
        return _NUMBER.run_validation(raw)
    except serializers.ValidationError:
        raise Bad(code) from None


def _whole(raw, least, most, code):
    value = _number(raw, code)
    if value != int(value) or not least <= value <= most:
        raise Bad(code)
    return value


def _money(raw, decimals):
    """Exactly the amount that was typed. What does not fit the currency is refused and never rounded."""
    if isinstance(raw, float):
        raw = int(raw) if raw.is_integer() else repr(raw)
        # Such a number may have lost digits before it came here: 99999999999999.99 arrives as ….98.
        if isinstance(raw, str) and len(raw.lstrip("-0.").replace(".", "")) > 15:
            raise Bad("not_money")
    amount = None if isinstance(raw, bool) else _AMOUNT.fullmatch(str(raw).strip())
    if not amount:
        raise Bad("not_money")
    if len(amount[1] or "") > decimals:
        raise Bad("too_many_decimals")
    return Decimal(amount[0])


def _options(raw, option_ids):
    """Each option once, in the order in which they are offered."""
    if not isinstance(raw, list):
        raise Bad("unknown_option")
    if len(raw) > MOST_VALUES:
        raise Bad("too_many_values")
    chosen = {str(id) for id in raw}
    if chosen - set(option_ids):
        raise Bad("unknown_option")
    return [id for id in option_ids if id in chosen] or None


def _link(raw):
    address = raw.strip() if isinstance(raw, str) else ""
    # `isprintable` also finds the invisible characters that make an address look like another one.
    if len(address) > _LONGEST_LINK or not address.isprintable() or not _LINK.fullmatch(address):
        raise Bad("not_a_link")
    return address


def _email(raw):
    try:
        return _EMAIL.run_validation(raw)
    except serializers.ValidationError:
        raise Bad("not_an_email") from None


def _phone(raw):
    number = raw.strip().translate(_WESTERN) if isinstance(raw, str) else ""
    if sum(map(str.isdigit, number)) not in _DIGITS or not _PHONE.fullmatch(number):
        raise Bad("not_a_phone")
    return number


def _ids(raw):
    """Each once, in the order in which they were chosen."""
    if not isinstance(raw, list):
        raise Bad("not_an_id")
    if len(raw) > MOST_VALUES:
        raise Bad("too_many_values")
    return list(dict.fromkeys(map(_id, raw))) or None


def _id(raw):
    try:
        return UUID(raw)
    except (AttributeError, TypeError, ValueError):
        raise Bad("not_an_id") from None


def _date(raw):
    try:
        value = date.fromisoformat(raw)
    except (TypeError, ValueError):
        raise Bad("not_a_date") from None
    # Python also reads 20270131 and 2027-W04-7.
    if value.isoformat() != raw:
        raise Bad("not_a_date")
    return value


def _datetime(raw):
    try:
        value = datetime.fromisoformat(raw)
        # Without an offset it would be a different moment for each reader.
        if value.tzinfo:
            return value.astimezone(UTC)
    except (OverflowError, TypeError, ValueError):
        pass
    raise Bad("not_a_datetime")


@transaction.atomic
def template_types(project, department_id):
    """The same active types for the editor and the plan. The caller checks the destination."""
    where = ~Q(key="")
    if department_id:
        where |= Q(department_id=department_id)
    if project:
        where = (where | Q(project=project)) & Q(issue_type__workspace_id=project.workspace_id)
    return (
        ItemType.objects.filter(where, issue_type__deleted_at=None, issue_type__is_active=True)
        .exclude(category=ItemType.Category.REQUEST)
        .order_by("project_id", "issue_type__level", "id")
    )


TYPE_COLOR = re.compile(r"(#[0-9a-fA-F]{6})?")


def type_logo(color):
    """A colour where Plane keeps the icon of a type. A project's own types have no icon."""
    return {"in_use": "icon", "icon": {"background_color": color}} if color else {}


def color_of(item_type):
    return (item_type.issue_type.logo_props.get("icon") or {}).get("background_color", "")


def create_type(department, name_en, name_ar, icon):
    """A request type of a department, with the row in Plane's table that its work items point to.

    `icon` is what Plane's own icon picker gives, as in the `logo_props` of a project.
    """
    issue_type = IssueType.objects.create(workspace=the_workspace(), name=name_en or name_ar, logo_props=icon)
    return ItemType.objects.create(
        issue_type=issue_type, category="request", department=department, name_en=name_en, name_ar=name_ar
    )


@transaction.atomic
def update_type(item_type, name_en, name_ar, icon):
    """Change the name and the icon in both tables."""
    item_type.name_en, item_type.name_ar = name_en, name_ar
    item_type.save(update_fields=["name_en", "name_ar", "updated_at"])
    issue_type = item_type.issue_type
    issue_type.name, issue_type.logo_props = name_en or name_ar, icon
    issue_type.save()


def delete_type(item_type):
    """With its fields and their options. Only for a type that no work item ever had."""
    item_type.issue_type.delete(soft=False)


@transaction.atomic
def sync_questions(item_type, questions):
    """Make the fields and options of a form match its questions. Returns the questions with every ID filled in.

    A question that left the form keeps its field, because requests that were already sent show its answers.
    """
    old_fields = {str(row.id): row for row in Field.objects.filter(item_type=item_type)}
    old_options = {(row.field_id, str(row.id)): row for row in FieldOption.objects.filter(field__item_type=item_type)}
    fields, options, synced = [], [], []

    for question in questions:
        field = _take(old_fields, question["field_id"], question["field_id"]) or Field(
            scope_type="type", item_type=item_type, type=question["type"]
        )
        if field.type != question["type"]:
            raise Conflict("field_type_fixed", message_key="fields.errors.field_type_fixed")
        field.name_en, field.name_ar = question["label"]["en"], question["label"]["ar"]
        field.help_en, field.help_ar = question["help"]["en"], question["help"]["ar"]
        field.required = question["required"]
        field.config = _config(question)
        fields.append(field)

        choices = []
        for position, choice in enumerate(question.get("options") or ()):
            option = _take(old_options, choice["id"], (field.id, choice["id"])) or FieldOption(field=field)
            option.name_en, option.name_ar = choice["label"]["en"], choice["label"]["ar"]
            option.position, option.archived = position, False
            options.append(option)
            choices.append({**choice, "id": str(option.id)})
        synced.append({**question, "field_id": str(field.id), "options": choices, "config": field.config})
        if not field.config:
            del synced[-1]["config"]

    _save(Field, fields, "name_en", "name_ar", "help_en", "help_ar", "required", "config")
    _save(FieldOption, options, "name_en", "name_ar", "position", "archived")
    FieldOption.objects.filter(field__in=fields).exclude(id__in=[option.id for option in options]).update(archived=True)
    return synced


def _config(question):
    """Only an amount has one: its currency."""
    if question["type"] != "money":
        return {}
    return {"currency": (question.get("config") or {}).get("currency") or OrgSettings.get().currency}


def _take(rows, row_id, key):
    """The row with this ID, once. None for something new; an ID from another type is as unknown as a made-up one."""
    if row_id is None:
        return None
    try:
        return rows.pop(key)
    except KeyError:
        raise NotFound() from None


def _save(model, rows, *columns):
    model.objects.bulk_create(rows, update_conflicts=True, unique_fields=["id"], update_fields=[*columns, "updated_at"])
