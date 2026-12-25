# SPDX-License-Identifier: AGPL-3.0-only

"""The only module that reads and writes the value table. Who may see or change a value is decided by the caller."""

from datetime import UTC
from uuid import UUID

from django.db import transaction
from django.db.models import F, FilteredRelation, IntegerField, Max, Min, OuterRef, Q, Subquery, Value as Constant
from django.db.models.functions import Cast, Coalesce, Lower, NullIf

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.items import fields, money
from projectzero.items.field_models import FieldOption, Value
from projectzero.org import people
from projectzero.org.models import Department
from plane.db.models import FileAsset, Issue

COLUMNS = {
    "text": "value_text",
    "long_text": "value_text",
    "link": "value_text",
    "number": "value_number",
    "money": "value_number",
    "rating": "value_number",
    "progress": "value_number",
    "date": "value_date",
    "datetime": "value_datetime",
    "dropdown": "value_option_id",
    "labels": "value_option_id",
    "checkbox": "value_bool",
    "person": "value_person_id",
    "people": "value_person_id",
    "department": "value_department_id",
    "email": "value_text",
    "phone": "value_text",
    "relation": "value_item_id",
    "file": "value_asset_id",
    "files": "value_asset_id",
}

_on_set, _on_files_dropped = [], []


def on_set(fn):
    """Call `fn(issue_id, field_ids)` in the transaction of every `set`, after its values are written."""
    _on_set.append(fn)
    return fn


def on_files_dropped(fn):
    """Call `fn([(file_id, field_id)])` in the transaction of a `set` that removed files that no value holds any more,
    with the field that held each."""
    _on_files_dropped.append(fn)
    return fn


def set(issue_id, answers, questions, *, check_required):
    """Check the answers, then save them all or, if one is wrong, none.

    `answers` is `{field_id: raw}`. An empty answer removes the value, and a question that is not in `answers` keeps
    the value it has. Answers to anything that is not in `questions` are ignored. `questions` also decide which options
    are on offer: a published form keeps an option that its next draft no longer has. A question may have the `config`
    of its field. Whether the writer may open a related item is asked by the caller.
    """
    stored = Value.objects.filter(issue=issue_id)
    given, errors = {}, {}
    for question in questions:
        field_id = question["field_id"]
        if field_id not in answers:
            continue
        option_ids = [option["id"] for option in question.get("options") or ()]
        try:
            given[field_id] = fields.clean(question["type"], answers[field_id], option_ids, question.get("config"))
        except fields.Bad as bad:
            errors[field_id] = bad.code
    types = {question["field_id"]: question["type"] for question in questions}
    errors |= _unknown(issue_id, {id: value for id, value in given.items() if value is not None}, types)

    if check_required:
        # "I have read the rules" is not answered by leaving the box empty.
        answered = {str(value.field_id) for value in stored if value.value_bool is not False} - given.keys()
        answered |= {field_id for field_id, value in given.items() if value is not None and value is not False}
        for question in questions:
            if question["required"] and question["field_id"] not in answered:
                errors.setdefault(question["field_id"], "required")
    if errors:
        raise Invalid("invalid_answers", {"fields": errors}, message_key="fields.errors.invalid_answers")

    with transaction.atomic():
        # Two saves of one item at the same time take turns.
        Issue.all_objects.select_for_update(no_key=True).only("id").get(id=issue_id)
        removed = stored.filter(field__in=list(given), value_asset__isnull=False)
        removed = list(removed.values_list("value_asset_id", "field_id"))
        stored.filter(field__in=list(given)).delete()
        Value.objects.bulk_create(
            Value(issue_id=issue_id, field_id=field_id, position=position, **{COLUMNS[types[field_id]]: each})
            for field_id, value in given.items()
            if value is not None
            for position, each in enumerate(value if types[field_id] in fields.MULTI else [value])
        )
        for fn in _on_set:
            fn(issue_id, list(given))
        if removed and (dropped := _no_longer_held(removed)):
            for fn in _on_files_dropped:
                fn(dropped)


def _no_longer_held(pairs):
    held = {file_id for file_id, _ in files_held(files=[file_id for file_id, _ in pairs])}
    return [(file_id, field_id) for file_id, field_id in pairs if file_id not in held]


def files_held(*, issues=None, files=None, fields=None):
    """`[(file_id, field_id)]`: the files that are values of a field, on these items, with these IDs or in these fields.
    Each may be a list or a query of IDs."""
    where = Q(pk__in=[])
    for column, ids in (("issue__in", issues), ("value_asset__in", files), ("field__in", fields)):
        if ids is not None:
            where |= Q(**{column: ids})
    return list(Value.objects.filter(where, value_asset__isnull=False).values_list("value_asset_id", "field_id"))


def _unknown(issue_id, given, types):
    """The codes for people, departments, items and files that are not there, with one query for each kind."""
    kinds = {
        "person": (people.active(), "unknown_person"),
        "department": (Department.objects, "unknown_department"),
        "relation": (Issue.objects, "unknown_item"),
        "file": (
            FileAsset.objects.filter(
                issue=issue_id, entity_type="ISSUE_ATTACHMENT", is_uploaded=True, is_deleted=False
            ),
            "unknown_file",
        ),
    }
    errors = {}
    for kind, (rows, code) in kinds.items():
        wanted = {
            field_id: {*value} if types[field_id] in fields.MULTI else {value}
            for field_id, value in given.items()
            if fields.ONE_OF.get(types[field_id], types[field_id]) == kind
        }
        if wanted:
            found = {*rows.filter(id__in={id for ids in wanted.values() for id in ids}).values_list("id", flat=True)}
            errors |= {field_id: code for field_id, ids in wanted.items() if ids - found}
    return errors


def read(issue_ids, field_ids=None, *, error_locale=None):
    """`{issue_id: {field_id: value}}` for item IDs as UUIDs. Field and option IDs are text, as in the questions.

    With `field_ids` nothing of any other field is loaded. Only the screen requesting `error_locale` shows
    calculation errors. Plain readers, including exports, still see a missing value.
    """
    found = {issue_id: {} for issue_id in issue_ids}
    rows = Value.objects.filter(issue__in=list(found)).order_by("position")
    if field_ids is not None:
        rows = rows.filter(field__in=list(field_ids))
    extra = ("computed", "error") if error_locale else ()
    for row in rows.values("issue_id", "field_id", "field__type", "field__config", *COLUMNS.values(), *extra):
        field_id = str(row["field_id"])
        if error_locale and row["computed"] and row["error"] and row["field__type"] in fields.COMPUTED:
            error = row["error"]
            found[row["issue_id"]][field_id] = {
                "error": error,
                "message": i18n.t(f"formulas.result.{error}", error_locale),
            }
            continue
        field_type = fields.stored_type(row["field__type"], row["field__config"])
        # Empty when the type of the field changed at the moment when the value was saved.
        if field_type is None or (stored := row[COLUMNS[field_type]]) is None:
            continue
        value = as_json(field_type, stored, row["field__config"])
        if field_type in fields.MULTI:
            found[row["issue_id"]].setdefault(field_id, []).append(value)
        else:
            found[row["issue_id"]][field_id] = value
    return found


def read_stored(issue_ids, field_types):
    """`{issue_id: {field_id: value}}` as Python keeps it, for formulas: a number as `Decimal`, a date as `date`, an
    option as its ID. `field_types` maps each field ID to its stored type. Fields with several values are left out."""
    found = {issue_id: {} for issue_id in issue_ids}
    single = {field_id: kind for field_id, kind in field_types.items() if kind and kind not in fields.MULTI}
    rows = Value.objects.filter(issue__in=list(found), field__in=list(single))
    for row in rows.values("issue_id", "field_id", *COLUMNS.values()):
        field_id = str(row["field_id"])
        if (stored := row[COLUMNS[single[field_id]]]) is not None:
            found[row["issue_id"]][field_id] = str(stored) if isinstance(stored, UUID) else stored
    return found


def as_json(field_type, value, config):
    """What `fields.clean` gives, or one value of a field with several, as it is sent to the web."""
    match field_type:
        case "number":
            return f"{value.normalize():f}"
        case "money":
            # A number that became money may have more digits than the currency. They are shown, not rounded away.
            places = max(money.decimals(config.get("currency")), -value.normalize().as_tuple().exponent)
            return f"{value:.{places}f}"
        case "rating" | "progress":
            return int(value)
        case "date":
            return value.isoformat()
        case "datetime":
            return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return str(value) if isinstance(value, UUID) else value


def write_results(issue_id, results):
    """Store what formulas calculated for one item: `{field_id: (stored_type, value, error)}`. A result without a value
    keeps its error code and no value, never zero. Only rows that change are written."""
    stored = {str(row.field_id): row for row in Value.objects.filter(issue=issue_id, field__in=list(results))}
    changed = []
    for field_id, (field_type, value, error) in results.items():
        row = stored.get(field_id)
        wanted = dict.fromkeys(COLUMNS.values())
        if value is not None:
            wanted[COLUMNS[field_type]] = value
        if row is None:
            if value is None and not error:
                continue
            Value.objects.create(issue_id=issue_id, field_id=field_id, computed=True, error=error, **wanted)
            changed.append(field_id)
        elif any(getattr(row, column) != each for column, each in wanted.items()) or row.error != error:
            for column, each in wanted.items():
                setattr(row, column, each)
            row.computed, row.error = True, error
            row.save()
            changed.append(field_id)
    return changed


def changed_since(issue_ids, moment):
    """One of these items whose value somebody wrote after `moment`, or None. Computed values do not count, because
    nobody writes them."""
    found = Value.objects.filter(issue_id__in=issue_ids, computed=False, updated_at__gt=moment)
    return found.values_list("issue_id", flat=True).first()


def last_written(issue_ids):
    """`{issue_id: moment}`: when somebody last wrote a value of these items. Computed values do not count."""
    rows = Value.objects.filter(issue__in=issue_ids, computed=False).order_by().values_list("issue")
    return dict(rows.annotate(last=Max("updated_at")))


def pointing_at(issue_ids):
    """`[(item id, id of one of these items)]` for each relation field that names one of them. The first is None for a
    value of a client."""
    rows = Value.objects.filter(value_item__in=issue_ids, issue__deleted_at=None)
    return list(rows.values_list("issue_id", "value_item_id"))


def count_items(field_id):
    """How many items hold a value of this field."""
    return Value.objects.filter(field=field_id, issue__deleted_at=None).values("issue").distinct().count()


def for_outer(field_id, outer="pk"):
    """The values of this field on the item of an outer query, for a subquery: filters, sorting and cards."""
    return Value.objects.filter(field=field_id, issue=OuterRef(outer))


def sort_key(field_id, field_type):
    """One value per item of an outer query to sort a list by. An option sorts by its place in the list of
    the field and not by its name, a field with several values by the first of them, a person by name, text without
    regard to case and an empty box as one that is not ticked. `field_type` is the stored type."""
    rows = for_outer(field_id).order_by()
    if field_type in fields.MULTI:
        first = Lower("value_person__display_name") if field_type == "people" else "value_option__position"
        return Subquery(rows.values("issue").annotate(first=Min(first)).values("first")[:1])
    column = {
        "dropdown": F("value_option__position"),
        "person": Lower("value_person__display_name"),
        "text": Lower("value_text"),
        "long_text": Lower("value_text"),
        "link": Lower("value_text"),
        "email": Lower("value_text"),
        "phone": F("value_text"),
        "department": _department_name(),
    }.get(field_type, F(COLUMNS[field_type]))
    found = Subquery(rows.annotate(key=column).values("key")[:1])
    return Coalesce(found, False) if field_type == "checkbox" else found


def _department_name():
    first, other = ("ar", "en") if i18n.current_locale() == "ar" else ("en", "ar")
    return Lower(Coalesce(NullIf(f"value_department__name_{first}", Constant("")), f"value_department__name_{other}"))


def with_number(queryset, field_id, alias):
    """Join one authorized numeric field to the caller's issues. Single values are written at position zero.

    The unique key on (field, issue, position) prevents the join from multiplying rows. Referencing the alias in a
    projection keeps items without a value, which the dashboard counts separately.
    """
    return queryset.alias(
        **{
            alias: FilteredRelation(
                "pz_value",
                condition=Q(pz_value__field=field_id, pz_value__position=0, pz_value__value_number__isnull=False),
            )
        }
    )


def group_key(queryset, field_id, field_type, name):
    """The items of `queryset` with `name` holding the value of the field, one row for each value: an item with two
    labels is in two groups, as with Plane's labels, and an item without a value is once in the group None. A box that
    is not ticked is False either way, and a rating is a whole number."""
    joined = f"pz_value_{name.rpartition('_')[2].replace('-', '')}"
    column = F(f"{joined}__{COLUMNS[field_type]}")
    if field_type == "checkbox":
        column = Coalesce(column, False)
    elif field_type == "rating":
        column = Cast(column, IntegerField())
    queryset = queryset.alias(**{joined: FilteredRelation("pz_value", condition=Q(pz_value__field=field_id))})
    return queryset.annotate(**{name: column})


def group_values(field_id, field_type, issues):
    """The groups that a list grouped by the field has, as `group_key` names them: every option in its order, both
    states of a box, and otherwise the values that `issues` hold. The group None comes last."""
    if field_type in ("dropdown", "labels"):
        options = FieldOption.objects.filter(field=field_id).order_by("position", "created_at")
        return [*options.values_list("id", flat=True), "None"]
    if field_type == "checkbox":
        return [True, False]
    rows = Value.objects.filter(field=field_id, issue__in=issues.values("id"))
    column = Cast(COLUMNS[field_type], IntegerField()) if field_type == "rating" else F(COLUMNS[field_type])
    held = rows.annotate(key=column).order_by("key").values_list("key", flat=True).distinct()
    return [*held, "None"]
