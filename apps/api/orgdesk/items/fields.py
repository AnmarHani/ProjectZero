# SPDX-License-Identifier: AGPL-3.0-only

"""Item types, their fields, and what counts as a correct answer to each type of field."""

from datetime import date

from django.db import transaction
from rest_framework import serializers

from orgdesk.core.errors import Conflict, NotFound
from orgdesk.items.field_models import Field, FieldOption, ItemType
from orgdesk.org.workspace import the_workspace
from plane.db.models import IssueType

BASIC_TYPES = ("text", "long_text", "number", "date", "dropdown", "checkbox")

_TEXTS = {
    "text": serializers.CharField(max_length=255, trim_whitespace=False),
    "long_text": serializers.CharField(max_length=10_000, trim_whitespace=False),
}
_NUMBER = serializers.DecimalField(max_digits=20, decimal_places=6)


class Bad(ValueError):
    """The answer does not fit its field. The text for people is `fields.errors.<code>`."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def clean(field_type, raw, option_ids=()):
    """The value to store, or None when there is no answer. `option_ids` are the options one may choose now."""
    if field_type not in BASIC_TYPES:
        raise Bad("unsupported_type")
    if raw is None or raw == "":
        return None
    match field_type:
        case "number":
            try:
                return _NUMBER.run_validation(raw)
            except serializers.ValidationError:
                raise Bad("not_a_number") from None
        case "date":
            return _date(raw)
        case "dropdown":
            if str(raw) not in map(str, option_ids):
                raise Bad("unknown_option")
            return str(raw)
        case "checkbox":
            if not isinstance(raw, bool):
                raise Bad("not_a_checkbox")
            return raw
        case _:
            try:
                return _TEXTS[field_type].run_validation(raw)
            except serializers.ValidationError as error:
                raise Bad("too_long" if "max_length" in error.get_codes() else "unsupported_type") from None


def _date(raw):
    try:
        value = date.fromisoformat(raw)
    except (TypeError, ValueError):
        raise Bad("not_a_date") from None
    # Python also reads 20270131 and 2027-W04-7.
    if value.isoformat() != raw:
        raise Bad("not_a_date")
    return value


@transaction.atomic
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
        fields.append(field)

        choices = []
        for position, choice in enumerate(question.get("options") or ()):
            option = _take(old_options, choice["id"], (field.id, choice["id"])) or FieldOption(field=field)
            option.name_en, option.name_ar = choice["label"]["en"], choice["label"]["ar"]
            option.position, option.archived = position, False
            options.append(option)
            choices.append({**choice, "id": str(option.id)})
        synced.append({**question, "field_id": str(field.id), "options": choices})

    _save(Field, fields, "name_en", "name_ar", "help_en", "help_ar", "required")
    _save(FieldOption, options, "name_en", "name_ar", "position", "archived")
    FieldOption.objects.filter(field__in=fields).exclude(id__in=[option.id for option in options]).update(archived=True)
    return synced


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
