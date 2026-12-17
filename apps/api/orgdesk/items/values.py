# SPDX-License-Identifier: AGPL-3.0-only

"""The only module that reads and writes the value table. Who may see or change a value is decided by the caller."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from django.db import transaction

from orgdesk.core.errors import Invalid
from orgdesk.items import fields
from orgdesk.items.field_models import FieldOption, Value
from plane.db.models import Issue

COLUMNS = {
    "text": "value_text",
    "long_text": "value_text",
    "number": "value_number",
    "date": "value_date",
    "dropdown": "value_option_id",
    "checkbox": "value_bool",
}


def set(issue_id, answers, questions, *, check_required):
    """Check the answers, then save them all or, if one is wrong, none.

    `answers` is `{field_id: raw}`. An empty answer removes the value, and a question that is not in `answers` keeps
    the value it has. Answers to anything that is not in `questions` are ignored.
    """
    dropdowns = [question["field_id"] for question in questions if question["type"] == "dropdown"]
    options = FieldOption.objects.filter(field__in=dropdowns, archived=False)
    current = {str(option_id) for option_id in options.values_list("id", flat=True)}
    stored = Value.objects.filter(issue=issue_id)
    new, errors = {}, {}
    for question in questions:
        field_id, field_type = question["field_id"], question["type"]
        if field_id not in answers:
            continue
        option_ids = [option["id"] for option in question.get("options") or () if option["id"] in current]
        try:
            value = fields.clean(field_type, answers[field_id], option_ids)
        except fields.Bad as bad:
            errors[field_id] = bad.code
            continue
        new[field_id] = (
            None if value is None else Value(issue_id=issue_id, field_id=field_id, **{COLUMNS[field_type]: value})
        )

    if check_required:
        after = {str(field_id): True for field_id in stored.values_list("field_id", flat=True)} | new
        for question in questions:
            if question["required"] and after.get(question["field_id"]) is None:
                errors.setdefault(question["field_id"], "required")
    if errors:
        raise Invalid("invalid_answers", {"fields": errors}, message_key="fields.errors.invalid_answers")

    with transaction.atomic():
        # Two saves of one item at the same time take turns.
        Issue.all_objects.select_for_update(no_key=True).only("id").get(id=issue_id)
        stored.filter(field__in=list(new)).delete()
        Value.objects.bulk_create(value for value in new.values() if value)


def read(issue_ids):
    """`{issue_id: {field_id: value}}` for item IDs as UUIDs. Field and option IDs are text, as in the questions."""
    found = {issue_id: {} for issue_id in issue_ids}
    rows = Value.objects.filter(issue__in=list(found)).values("issue_id", "field_id", "field__type", *COLUMNS.values())
    for row in rows:
        found[row["issue_id"]][str(row["field_id"])] = _as_json(row[COLUMNS[row["field__type"]]])
    return found


def _as_json(value):
    match value:
        case Decimal():
            return f"{value.normalize():f}"
        case date():
            return value.isoformat()
        case UUID():
            return str(value)
    return value
