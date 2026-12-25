# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Goal, calendar and task list adapters. Queries here operate only on the compiler's filtered rows."""

import calendar
import re
from datetime import date
from decimal import Decimal

from django.db.models import F

from projectzero.core import i18n
from projectzero.ins import buckets, spec
from plane.db.models import State, User


def calculation(kind, checked):
    """A calendar is a daily count. A list uses the same count and scope as its drill drawer."""
    if kind not in ("calendar", "task_list", *spec.PLANNING):
        return checked
    group = {"key": checked["date_key"], "bucket": "day"} if kind == "calendar" else None
    return checked | {
        "measures": checked.get("measures", [{"fn": "count"}]),
        "group_by": group,
        "combine": None,
        "target": None,
        "sort": "label",
    }


def month_range(month, now):
    if month is None:
        first = now.astimezone(buckets.settings_clock()[0]).date().replace(day=1)
    elif re.fullmatch(r"[0-9]{4}-[0-9]{2}", month):
        first = date.fromisoformat(month + "-01")
    else:
        raise ValueError("Expected YYYY-MM")
    return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])


def share(value, target):
    if value is None:
        return None
    return float(max(0, min(1, Decimal(str(value)) / Decimal(str(target)))))


def list_order(source, sort):
    if sort == "due":
        key = {
            "work_items": "target_date",
            "requests": "issue__target_date",
            "approval_steps": "escalate_at",
        }[source.name]
        return (F(key).asc(nulls_last=True), *source.order_by)
    if sort == "oldest":
        return tuple(key.removeprefix("-") for key in source.order_by)
    return source.order_by


def task_rows(items, plan, options):
    source = plan.source
    ids = list(items.order_by(*list_order(source, options["sort"])).values_list("pk", flat=True)[: options["limit"]])
    if not ids:
        return []
    visible = items.filter(pk__in=ids)
    found = {row["id"]: row for row in source.format_rows(visible, plan.viewer_id)}
    people = User.objects.in_bulk({uid for row in found.values() for uid in row["assignee_ids"]})
    states = (
        State.objects.in_bulk({row["state_id"] for row in found.values() if row["state_id"]})
        if source.name == "work_items"
        else {}
    )
    projects = dict(visible.values_list("project_id", "project__name")) if source.name == "work_items" else {}
    result = []
    for pk in ids:
        if pk not in found:
            continue
        row = found[pk]
        step = row.get("approval_step")
        due = step["due_at"] if step else row.get("target_date")
        if pz := row.get("pz"):
            ref = pz["number"]
            place = pz["department"]["label"]
            status = step["target_state"] if step else pz["status"]["label"]
        else:
            ref = f"{row['project_identifier']}-{row['sequence_id']}"
            place = projects.get(row["project_id"], "")
            status = states[row["state_id"]].name if row["state_id"] in states else ""
        result.append(
            row
            | {
                "ref": str(ref),
                "place": place,
                "name": f"{row['name']} · {step['name'] or step['number']}" if step else row["name"],
                "status": status,
                "due": due.isoformat() if due else None,
                "assignees": [people[uid].display_name for uid in row["assignee_ids"] if uid in people],
            }
        )
    return result


def list_table(result, locale):
    keys = result["columns"]
    headers = [i18n.t(f"dashboards.column.{key}", locale) for key in keys]
    rows = [
        [", ".join(item[key]) if key == "assignees" else str(item[key] or "") for key in keys]
        for item in result["rows"]
    ]
    return headers, rows
