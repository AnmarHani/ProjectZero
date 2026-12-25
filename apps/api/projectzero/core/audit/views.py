# SPDX-License-Identifier: AGPL-3.0-only

import csv
from datetime import UTC
from itertools import batched
from operator import itemgetter

from django.db import transaction
from django.http import StreamingHttpResponse
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import audit, i18n
from projectzero.core.audit import read
from projectzero.core.errors import Invalid
from projectzero.core.permissions import ORG_AUDIT_READ
from projectzero.core.place import given
from projectzero.core.views import PzAPIView
from plane.utils.csv_utils import sanitize_csv_row
from plane.utils.paginator import BasePaginator

EXPORTED = "audit.exported"
audit.register_action(EXPORTED, "audit", keys=("actor", "action", "target", "place", "from", "to", "ip"))

MOST_ROWS = 50_000
COLUMNS = (
    "id",
    "at",
    "actor",
    "action_label",
    "sentence",
    "place",
    "target_ref",
    "ip",
    "reason",
    "before",
    "after",
    "ai_assisted",
    "via",
    "redacted",
)


class Filters(serializers.Serializer):
    actor = serializers.UUIDField(required=False)
    action = serializers.CharField(required=False)
    target = serializers.CharField(required=False)
    place = serializers.CharField(required=False)
    to = serializers.DateTimeField(required=False)
    ip = serializers.IPAddressField(required=False)

    def get_fields(self):
        return super().get_fields() | {"from": serializers.DateTimeField(required=False)}

    def validate_action(self, action):
        if action not in audit.ACTIONS:
            raise serializers.ValidationError("Nothing is recorded under this name", code="invalid_choice")
        return action

    def validate_place(self, place):
        return given(place)


def _filters(request):
    """Those that are set. The web sends an empty one for a field that was cleared."""
    query = Filters(data={name: value for name, value in request.query_params.items() if value})
    query.is_valid(raise_exception=True)
    return query.validated_data


class AuditView(BasePaginator, PzAPIView):
    """Who changed what. `to` is the first moment that is not asked for any more."""

    access_rule = ORG_AUDIT_READ

    def get(self, request):
        return self.paginate(
            request,
            queryset=read.entries(request.user, _filters(request)),
            on_results=lambda rows: read.shown(request.user, rows, i18n.locale_of(request.user)),
            default_per_page=50,
            max_per_page=100,
        )


class AuditActionsView(PzAPIView):
    """What the filter `action` takes, with its name in the language of the reader."""

    access_rule = ORG_AUDIT_READ

    def get(self, request):
        locale = i18n.locale_of(request.user)
        actions = [{"name": name, "label": i18n.t(f"audit.action.{name}", locale)} for name in audit.ACTIONS]
        return Response({"results": sorted(actions, key=itemgetter("label"))})


class AuditExportView(PzAPIView):
    """The same entries as a file for a spreadsheet."""

    access_rule = ORG_AUDIT_READ

    def get(self, request):
        filters, locale = _filters(request), i18n.locale_of(request.user)
        rows = read.entries(request.user, filters)
        if (count := rows.count()) > MOST_ROWS:
            details = {"rows": count, "limit": MOST_ROWS}
            raise Invalid("range_too_large", details, message_key="audit.range_too_large")
        with transaction.atomic():
            own = audit.record(EXPORTED, actor=request.user, after=dict(filters))
        # What was there when it was asked for, so without the entry about this export.
        lines = _lines(request.user, rows.filter(id__lt=own.id), locale)
        headers = {"Content-Disposition": 'attachment; filename="audit-log.csv"'}
        return StreamingHttpResponse(lines, content_type="text/csv; charset=utf-8", headers=headers)


class _Line:
    """Gives the CSV writer's text back instead of keeping it."""

    def write(self, text):
        return text


def _lines(viewer, rows, locale):
    """Runs while the answer is sent, when there is no current request any more."""
    write = csv.writer(_Line()).writerow
    # Without the mark in front, Excel takes Arabic for another alphabet.
    yield "﻿" + write([i18n.t(f"audit.column.{name}", locale) for name in COLUMNS])
    for some in batched(rows.iterator(chunk_size=1000), 1000):
        for entry in read.shown(viewer, some, locale):
            yield write(sanitize_csv_row(_cells(entry, locale)))


def _cells(entry, locale):
    separator = i18n.t("audit.separator", locale)

    def values(name):
        """`before` or `after`, one value on each line of the cell."""
        shown = [(each["label"], read.as_line(each["value"], separator)) for each in entry.get(name) or ()]
        return "\n".join(f"{label}: {'' if value is None else value}" for label, value in shown)

    cells = entry | {
        "at": entry["at"].astimezone(UTC).isoformat(timespec="seconds"),
        "actor": entry["actor"]["display_name"] if entry.get("actor") else "",
        "place": read.place_text(entry["place"], locale) if entry["place"] else "",
        "before": values("before"),
        "after": values("after"),
        "via": entry["via"]["name"] if entry.get("via") else "",
        **{name: i18n.t("audit.yes", locale) if entry.get(name) else "" for name in ("ai_assisted", "redacted")},
    }
    return [cells.get(name, "") for name in COLUMNS]
