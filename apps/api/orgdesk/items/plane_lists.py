# SPDX-License-Identifier: AGPL-3.0-only

"""Plane's lists of work items sorted and grouped by fields (FR-08.5, design 8.1, patch P7).

A list names a field as `customproperty_<field ID>`, as filters and exports do. Plane's four list functions ask here,
and so does its paginator before it groups. A field that the reader may not see is treated like one that does not
exist: Plane sorts by its default, and the list comes without that grouping. Sorting by such a field would rank the
items by values that nobody shows, and grouping by it would print the values as headings.

The web loads more of one group with `field_group=customproperty_<field ID>:<group>` (and `field_sub_group`), which
Plane's legacy filters ask here for (FR-08.5, TK-210).
"""

import re

from crum import get_current_request, get_current_user
from django.core.exceptions import ValidationError
from django.db.models import F

from orgdesk.core import hooks
from orgdesk.items import field_access, fields, values
from plane.db.models import Issue

KEY = re.compile(r"^customproperty_([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$")
# By the stored type, so a formula sorts and groups as its result. Files and related items do neither, because the
# order of names that a reader may not open would tell something of them.
SORTED = frozenset(values.COLUMNS) - {"file", "relation"}
GROUPED = frozenset(("dropdown", "labels", "person", "checkbox", "date", "rating"))
SORT = "od_sort"
GROUP_PARAMS = ("field_group", "field_sub_group")
NONE = "None"


def ordered(queryset, order_by):
    """`(queryset, key)` sorted by a field, as Plane's `order_issue_queryset` returns them, or None for Plane."""
    descending = str(order_by).startswith("-")
    found = _field(str(order_by).removeprefix("-"), SORTED)
    if found is None:
        return None
    queryset = queryset.annotate(**{SORT: values.sort_key(*found)})
    term = F(SORT).desc(nulls_last=True) if descending else F(SORT).asc(nulls_last=True)
    return queryset.order_by(term, "-created_at"), f"-{SORT}" if descending else SORT


def grouped(queryset, group_by, sub_group_by):
    """The queryset with a column for each field that it is grouped by, named as the list names the field."""
    for key in {group_by, sub_group_by}:
        if found := _field(key, GROUPED):
            queryset = values.group_key(queryset, *found, key)
    return queryset


def with_group_columns(columns, issues, group_by, sub_group_by):
    """The columns that Plane reads for each item, with those of the fields that `grouped` added, since the paginator
    takes the group of an item from them."""
    return [*columns, *(key for key in (group_by, sub_group_by) if is_group_column(key, issues))]


def group_values(field, issues):
    """The groups of a list grouped by a field, or None for Plane."""
    found = _field(field, GROUPED)
    return None if found is None else values.group_values(*found, issues=issues)


def kept_groups(group_by, sub_group_by):
    """`(group, sub group)` that a list keeps. A field that cannot group it for this reader, because they may not see
    it, it does not exist or its type does not group, gives the list without that grouping, and without the sub groups
    too when it is the group, as Plane sends a list grouped by nothing. So a saved view grouped by such a field still
    opens, and a hidden field reads as one that does not exist. Any other key is Plane's to check."""
    if _is_lost(group_by):
        return None, None
    return group_by, None if _is_lost(sub_group_by) else sub_group_by


def group_filters(query_params, method, prefix=""):
    """Plane's filters for one group of a list grouped by a field, from `field_group` and `field_sub_group`. A field
    that cannot group the list for this reader is ignored, as `kept_groups` drops it, and a group that no value of the
    field can be matches nothing. Only a list that is read asks, since a saved view keeps its filters as JSON."""
    if method != "GET":
        return {}
    rows = None
    for param in GROUP_PARAMS:
        key, _, group = str(query_params.get(param, "")).partition(":")
        found = _field(key, GROUPED)
        if found is None or not group:
            continue
        held = _holding(found, group, f"od_{param}_{str(found[0]).replace('-', '')}")
        rows = held if rows is None else rows.filter(id__in=held)
    return {} if rows is None else {f"{prefix}id__in": rows.values("id")}


def _holding(field, group, name):
    """The items in one group of the field, as `values.group_key` names the groups: None for an item without a value,
    and False for a box that is not ticked, ticked or not."""
    rows = values.group_key(Issue.objects.all(), *field, name)
    if group == NONE:
        return rows.filter(**{f"{name}__isnull": True}).values("id")
    try:
        value = rows.query.annotations[name].output_field.to_python(group)
    except (ValidationError, ValueError, TypeError):
        return Issue.objects.none().values("id")
    return rows.filter(**{name: value}).values("id")


def _is_lost(key):
    return bool(key) and bool(KEY.match(str(key))) and _field(key, GROUPED) is None


def is_group_column(key, queryset):
    """Whether the paginator may group by `key`: only a column that `grouped` added, which it adds only for a field
    that the reader may see."""
    return bool(KEY.match(str(key))) and key in queryset.query.annotations


def _field(key, types):
    """`(field ID, stored type)` for a field that the reader may see and that can be used this way, or None."""
    match = KEY.match(str(key))
    user = get_current_user()
    if match is None or user is None or not user.is_authenticated:
        return None
    field = _seen_by(user).get(match[1])
    if field is None or (kind := fields.stored_type(field.type, field.config)) not in types:
        return None
    return field.id, kind


def _seen_by(user):
    """The fields the person may see, asked once per request: one list asks up to five times."""
    request = get_current_request()
    kept = getattr(request, "_od_list_fields", None)
    if kept is None or kept[0] != user.id:
        kept = (user.id, field_access.visible_everywhere(user.id))
        if request is not None:
            request._od_list_fields = kept
    return kept[1]


hooks.register("order_items_by_field", ordered)
hooks.register("group_items_by_field", grouped)
hooks.register("item_group_columns", with_group_columns)
hooks.register("item_field_group_values", group_values)
hooks.register("is_item_field_group", is_group_column)
hooks.register("kept_item_groups", kept_groups)
hooks.register("field_group_filters", group_filters)
