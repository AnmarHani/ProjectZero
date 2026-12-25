# SPDX-License-Identifier: AGPL-3.0-only

"""The three widgets a new dashboard may start with, so that the first screen already shows numbers."""

from projectzero.core import i18n
from projectzero.ins import spec
from projectzero.ins.dashboard_models import Card

COUNT = [{"fn": "count"}]
# Blocked is a group of ours that Plane keeps among the started ones; once the filter knows it, it is named too.
UNFINISHED = {"state_group__in": "backlog,unstarted,started,blocked"}
WITH_THE_DEPARTMENT = {"status__in": "open,in_progress,waiting_for_requester"}

# Name -> (title, kind, spec, layout) of each widget.
STARTERS = {
    "work_items": [
        (
            "open_work_items",
            "number",
            {"source": "work_items", "measures": COUNT, "filters": UNFINISHED},
            (0, 0, 12, 2),
        ),
        (
            "work_items_by_state",
            "bar",
            {"source": "work_items", "measures": COUNT, "group_by": {"key": "state__group"}},
            (0, 2, 6, 4),
        ),
        (
            "created_each_week",
            "line",
            {
                "source": "work_items",
                "measures": COUNT,
                "group_by": {"key": "created_at", "bucket": "week"},
                "filters": {"created_at__relative": "past:3:m"},
            },
            (6, 2, 6, 4),
        ),
    ],
    "requests": [
        (
            "open_requests",
            "number",
            {"source": "requests", "measures": COUNT, "filters": WITH_THE_DEPARTMENT},
            (0, 0, 6, 2),
        ),
        (
            "time_to_resolve",
            "number",
            {"source": "requests", "measures": [{"fn": "avg", "key": "time_to_resolve_hours"}]},
            (6, 0, 6, 2),
        ),
        (
            "requests_by_department",
            "bar",
            {"source": "requests", "measures": COUNT, "group_by": {"key": "department"}},
            (0, 2, 12, 4),
        ),
    ],
}


def add(dashboard, starter, locale):
    """Titles in the language of the person who creates it."""
    Card.objects.bulk_create(
        Card(
            dashboard=dashboard,
            kind=kind,
            title=i18n.t(f"dashboards.starter.{title}", locale),
            spec=spec.check(kind, body),
            layout=dict(zip("xywh", place, strict=True)),
        )
        for title, kind, body, place in STARTERS[starter]
    )
