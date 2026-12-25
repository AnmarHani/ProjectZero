# SPDX-License-Identifier: AGPL-3.0-only

"""Registry of dashboard card sources."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from projectzero.core import by_token


@dataclass(frozen=True)
class GroupDef:
    """One built-in non-date grouping key of a source.

    `annotate(queryset, alias)` returns the queryset with a group key under `alias`. A viewer-aware
    group also receives the viewer ID and locale. A multi-valued group can supply its own drill predicate
    through `match(queryset, key)` instead of filtering the annotated column.
    """

    annotate: Callable[..., Any]
    key_type: str = "uuid"
    viewer_aware: bool = False
    match: Callable[..., Any] | None = None


@dataclass(frozen=True)
class DateDef:
    """One built-in date or date-and-time grouping key of a source."""

    expression: Callable[[], Any]
    instants: bool


@dataclass(frozen=True)
class MeasureDef:
    """One built-in numeric/duration measure of a source."""

    expression: Callable[[Any, Any], Any]
    unit: str | None = None
    label_key: str = ""
    money: bool = False


@dataclass(frozen=True)
class Source:
    """Everything the card compiler needs to know about a source, without building querysets of its own."""

    name: str
    groups: dict[str, GroupDef]
    dates: dict[str, DateDef]
    measures: dict[str, MeasureDef]
    labels: Callable[[str, list[Any], Any, str], dict[Any, tuple[str, str | None]]]
    apply_filter: Callable[[Any, dict, Any], tuple[Any, list[str]]]
    scope_notice: Callable[[list[dict], Any], bool]
    outer_ref: str = "pk"
    custom_fields: bool = True
    custom_group: Callable[[Any, Any, str, str], Any] | None = None
    count_label_key: str = ""
    visible_fields: Callable[[Any], dict] | None = None
    format_rows: Callable[[Any, Any], list[dict]] | None = None
    order_by: tuple[str, ...] = ("-created_at", "pk")
    extra: dict[str, Any] = field(default_factory=dict)


_sources: dict[str, Source] = {}

# The areas that an access token needs, besides the one of dashboards, before a card shows it this source.
AREAS = {
    "work_items": ("work",),
    "status_history": ("work",),
    "cycle_history": ("work",),
    "requests": ("requests",),
    "service_targets": ("requests",),
    "request_ratings": ("requests",),
    "approval_steps": ("approvals", "requests"),
    "pending_approvals": ("approvals", "requests"),
    "time_entries": ("time", "work"),
    "project_budgets": ("time", "work"),
    "availability": ("people", "work"),
    "meetings": ("meetings", "work"),
    "form_answers": ("forms",),
}


def register(
    name,
    *,
    groups,
    measures,
    labels,
    dates=None,
    apply_filter=None,
    scope_notice=None,
    outer_ref="pk",
    custom_fields=True,
    custom_group=None,
    count_label_key="",
    visible_fields=None,
    format_rows=None,
    order_by=("-created_at", "pk"),
):
    """Register a card source under `name`."""
    source = Source(
        name=name,
        groups=dict(groups),
        dates=dict(dates or {}),
        measures=dict(measures),
        labels=labels,
        apply_filter=apply_filter or (lambda qs, _tree, _viewer: (qs, [])),
        scope_notice=scope_notice or (lambda _trees, _viewer: True),
        outer_ref=outer_ref,
        custom_fields=custom_fields,
        custom_group=custom_group,
        count_label_key=count_label_key or f"dashboards.count.{name}",
        visible_fields=visible_fields,
        format_rows=format_rows,
        order_by=tuple(order_by),
    )
    _sources[name] = source
    return source


def get(name):
    """The registered `Source` for `name`, or None if not registered."""
    return _sources.get(name)


def areas_of(names):
    """What an access token needs before it is shown widgets with these sources."""
    return sorted({"dashboards"}.union(*(AREAS.get(name, ()) for name in names)))


def is_given(name):
    """Whether the answer may hold this source. Only an access token without its areas may not."""
    return all(by_token.allows(area) for area in AREAS.get(name, ("",)))
