# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What a plan report or a progress report of a project says, as the model that the live server draws.

Everything is read with the access of the person who makes it. People's names, money and estimates are left out unless
they are switched on, and comments, notes and descriptions are never read here."""

import base64
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import cached_property

from django.db.models import Q

from projectzero.core import branding, i18n, zones
from projectzero.ins import dashboard_pdf, dashboard_text, dashboards, lens
from projectzero.ins.dashboard_models import Card
from projectzero.items import exports, item_values, status_sets
from projectzero.org.access import scoped
from projectzero.proj import overview
from projectzero.proj.tpl.answers import MONTHS, day
from plane.db.models import CycleIssue, IssueAssignee, ModuleIssue

PLAN, PROGRESS = "plan", "progress"
SECTIONS = {
    PLAN: ("summary", "milestones", "timeline", "tasks"),
    PROGRESS: ("status", "done", "next", "risks", "milestones", "cards", "budget"),
}
COLUMNS = ("status", "priority", "start", "due")
GROUPS = ("module", "cycle", "status", "none")
# As much as the renderer takes, and no more than somebody reads.
MOST_TASKS, PREVIEW_TASKS = 400, 40
MOST_IN_LIST = 60
BARS_IN_A_PIECE = 60  # what the drawing takes at once. The months stand above the bars again on every page.
MONTHS_ON_A_PAGE = {"landscape": 12, "portrait": 6}
PEOPLE_KEYS = {"assignees__id", "created_by", "user_id", "requester", "approver", "calendar_id"}
MONEY_MEASURES = {"budget_amount", "spent_amount", "expense_amount"}
TIME_MEASURES = {"estimate_points", "estimated_hours", "logged_hours"}
COLOURS = {"on_track": "#0E7A4E", "at_risk": "#8A5A00", "late": "#B4232F"}
NOTHING = "–"


class Content:
    """One report being put together."""

    def __init__(self, user, project, client, options, preview=False):
        self.user, self.project, self.client, self.options = user, project, client, options
        self.locale = options["locale"]
        self.today = zones.today()
        self.rows_left = PREVIEW_TASKS if preview else MOST_TASKS
        self.preview = preview
        [self.facts] = overview.rows(user.id, overview.open_projects(user.id).filter(id=project.id))
        self.items = (
            scoped.work_items(user.id)
            .queryset.filter(project=project)
            .exclude(state__group="cancelled")
            .annotate(milestone=overview.is_milestone(), group=status_sets.group_column())
            .select_related("state", "estimate_point")
        )

    def t(self, key, **params):
        return i18n.t(f"reports.{key}", self.locale, **params)

    def day(self, value):
        return day(value, self.locale) if value else NOTHING

    def model(self):
        """The whole report. A band is a heading with what stands under it."""
        bands = []
        for section in self.options["sections"]:
            found = getattr(self, f"_{section}")()
            if not found:
                continue
            found[0]["heading"] = self.t(f"section.{section}")
            bands += found
        brand = branding.current()
        first, last = self._period()
        lines = [(self.t("cover.project"), self.project.name)]
        if first and last:
            lines.append((self.t("cover.period"), f"{self.day(first)} – {self.day(last)}"))
        lines.append((self.t("cover.date"), self.day(self.today)))
        if self.options["people"] and (lead := self.facts["manager"]):
            lines.append((self.t("cover.manager"), lead["name"]))
        return {
            "version": 1,
            "locale": self.locale,
            "direction": "rtl" if self.locale == "ar" else "ltr",
            "page": {"size": self.options["size"], "orientation": self.options["orientation"]},
            "brand": {"name": brand.product_name, "color": brand.seed.upper(), "logo": dashboard_pdf.logo(brand)},
            "title": self.options["title"],
            "subtitle": None,
            "meta": [],
            "notes": [],
            "page_label": i18n.catalogue(self.locale, "dashboards_pdf")["page_label"],
            "cover": {
                "kind": self.t(f"kind.{self.options['kind']}"),
                "for": self.client and self.t("cover.for", client=self.client.name),
                "client_logo": self.client and _picture(self.client.logo),
                "lines": [{"label": label, "value": value} for label, value in lines],
                "path": self._path(first, last),
            },
            "running": self.t("running", title=self.options["title"], date=self.day(self.today)),
            "rows": bands,
        }

    def _period(self):
        """The chosen days, or those of the plan."""
        return self.options["from"] or self.facts["starts"], self.options["to"] or self.facts["ends"]

    def _path(self, first, last):
        """The way of the project from its first day to its last, with the milestones and today on it."""
        first, last = self.facts["starts"] or first, self.facts["ends"] or last
        if not first or not last or last <= first:
            return None
        span = (last - first).days
        stops = self.items.filter(milestone=True, target_date__range=(first, last)).order_by("target_date")[:8]
        return {
            "from": self.day(first),
            "to": self.day(last),
            "today": (self.today - first).days / span if first <= self.today <= last else None,
            "stops": [
                {"at": (item.target_date - first).days / span, "done": item.group == "completed"} for item in stops
            ],
        }

    # The sections. Each gives its bands, or nothing when it has nothing to say at all.

    def _summary(self):
        facts = self.facts
        return [
            self._plain(
                self._facts_body(
                    (self.t("fact.starts"), self.day(facts["starts"])),
                    (self.t("fact.ends"), self.day(facts["ends"])),
                    (self.t("fact.tasks"), str(facts["total"])),
                    (self.t("fact.milestones"), str(self.items.filter(milestone=True).count())),
                )
            ),
            self._plain(self._done_bar()),
        ]

    def _status(self):
        health = self.facts["health"]
        status = health["status"]
        words = self.options["status_text"] or (health["chosen"] and health["chosen"]["reason"]) or ""
        # The suggestion may rest on the budget, which this reader may not be meant to know of.
        reasons = [each for each in health["reasons"] if self.options["money"] or "budget" not in each["code"]]
        if not words and status in ("late", "at_risk") and reasons:
            words = overview.reasons_text(reasons, self.locale)
        facts = self.facts
        return [
            self._plain(
                {
                    "kind": "callout",
                    "color": COLOURS.get(status),
                    "label": i18n.t(f"projects.health.{status or 'none'}", self.locale),
                    "paragraphs": [part.strip() for part in words.split("\n") if part.strip()][:40],
                }
            ),
            self._plain(self._done_bar()),
            self._plain(
                self._facts_body(
                    (self.t("fact.done"), str(facts["done"])),
                    (self.t("fact.open"), str(facts["total"] - facts["done"])),
                    (self.t("fact.late"), str(facts["late"])),
                    (self.t("fact.ends"), self.day(facts["ends"])),
                )
            ),
        ]

    def _done_bar(self):
        done, total = self.facts["done"], self.facts["total"]
        share = done / total if total else 0
        return {"kind": "progress", "ratio": share, "value": self.t("done_share", share=round(100 * share))}

    def _milestones(self):
        items = list(self.items.filter(milestone=True).order_by("target_date", "sequence_id")[:MOST_IN_LIST])
        columns = [("name", 3), ("due", 1), ("status", 1)]
        return [self._table(items, columns, self.t("empty.milestones"))]

    def _timeline(self):
        """In pieces of as many months as a page is wide for."""
        first, last = self._period()
        dated = Q(start_date__isnull=False) | Q(target_date__isnull=False)
        items = self.items.filter(dated)
        if first:
            items = items.filter(Q(target_date__gte=first) | Q(target_date=None, start_date__gte=first))
        if last:
            items = items.filter(Q(start_date__lte=last) | Q(start_date=None, target_date__lte=last))
        items = list(items.order_by("start_date", "target_date", "sequence_id")[: 40 if self.preview else 200])
        bars = [(item, item.start_date or item.target_date, item.target_date or item.start_date) for item in items]
        bars = [(item, min(start, end), max(start, end)) for item, start, end in bars]
        if not bars:
            return [self._message(self.t("empty.timeline"))]
        bars.sort(key=lambda bar: (bar[1], bar[2]))
        first = first or min(start for _, start, _ in bars)
        last = last or max(end for _, _, end in bars)
        orientation = self.options["orientation"]
        pieces = []
        for begin, end in _months(first, last, MONTHS_ON_A_PAGE[orientation]):
            inside = [bar for bar in bars if bar[1] <= end and bar[2] >= begin]
            for at in range(0, len(inside), BARS_IN_A_PIECE):
                pieces.append(self._plain(self._timeline_body(inside[at : at + BARS_IN_A_PIECE], begin, end)))
        return pieces[:2] if self.preview else pieces[:24]

    def _timeline_body(self, bars, first, last):
        span = (last - first).days + 1

        def at(value, after=0):
            return min(1, max(0, ((value - first).days + after) / span))

        return {
            "kind": "timeline",
            "from": self.day(first),
            "to": self.day(last),
            "ticks": [
                {"at": at(start), "label": MONTHS[self.locale][start.month - 1]} for start in _month_starts(first, last)
            ],
            "today": {"at": at(self.today), "label": self.t("today")} if first <= self.today <= last else None,
            "bars": [
                {
                    "label": item.name[:240],
                    "text": self.day(end) if item.milestone else f"{self.day(start)} – {self.day(end)}",
                    "start": at(start),
                    "end": at(end, 1),
                    "done": 1 if item.group == "completed" else 0,
                    "milestone": item.milestone,
                }
                for item, start, end in bars
            ],
        }

    def _tasks(self):
        """In phases: by module, cycle or status, whichever was chosen."""
        items = list(self.items.order_by("target_date", "sequence_id")[: self.rows_left + 1])
        count = self.items.count()
        phases = self._phases(items[: self.rows_left])
        columns = [("name", 4), *((name, 1) for name in COLUMNS if name in self.options["columns"])]
        columns += [("people", 1)] if self.options["people"] else []
        columns += [("estimate", 1)] if self.options["estimates"] else []
        columns += [(name, 1) for name in self.fields]
        if not items:
            return [self._message(self.t("empty.tasks"))]
        bands = [self._table(rows, columns, "", title=title) for title, rows in phases]
        if count > self.rows_left:
            bands[-1]["widgets"][0]["body"]["more"] = self.t("more", count=count - self.rows_left)
        return bands

    def _phases(self, items):
        """[(name, items)], the ones without a phase last."""
        by = self.options["group"]
        if by == "none" or not items:
            return [("", items)]
        ids = [item.id for item in items]
        if by == "status":
            name = {item.id: (item.state.sequence, item.state_id, item.state.name) for item in items if item.state_id}
        else:
            model, key = (ModuleIssue, "module") if by == "module" else (CycleIssue, "cycle")
            order = "sort_order" if by == "module" else "start_date"
            links = model.objects.filter(issue__in=ids).select_related(key).order_by(f"{key}__{order}", "created_at")
            name = {}
            for place, link in enumerate(links):
                its = getattr(link, key)
                name.setdefault(link.issue_id, (place, its.id, its.name))
        groups = {}
        for item in items:
            place = name.get(item.id)
            group = groups.setdefault(place and place[1], [place[0] if place else float("inf"), place, []])
            group[0] = min(group[0], place[0]) if place else group[0]
            group[2].append(item)
        ordered = sorted(groups.values(), key=lambda group: group[0])[:40]
        if len(ordered) == 1 and ordered[0][1] is None:
            return [("", items)]
        return [(place[2] if place else self.t(f"no_group.{by}"), rows) for _, place, rows in ordered]

    def _done(self):
        first, last = self.options["from"], self.options["to"]
        items = self.items.filter(group="completed").order_by("-completed_at", "sequence_id")
        if first:
            items = items.filter(completed_at__date__gte=first)
        if last:
            items = items.filter(completed_at__date__lte=last)
        return [self._list(items, [("name", 4), ("finished", 1)], "done")]

    def _next(self):
        """What starts or is due in as many days again as the report covers, at least two weeks."""
        first, last = self.options["from"], self.options["to"] or self.today
        until = last + timedelta(days=max(14, (last - first).days + 1 if first else 30))
        near = Q(target_date__range=(self.today, until)) | Q(start_date__range=(self.today, until))
        items = self.items.exclude(group="completed").filter(near).order_by("target_date", "start_date", "sequence_id")
        return [self._list(items, [("name", 4), ("start", 1), ("due", 1)], "next")]

    def _risks(self):
        words = [part.strip() for part in self.options["risks_text"].split("\n") if part.strip()][:40]
        late = Q(target_date__lt=self.today)
        items = self.items.exclude(group="completed").filter(late | Q(group="blocked")).order_by("target_date")
        bands = [self._plain({"kind": "text", "paragraphs": words})] if words else []
        if not words or items.exists():
            bands.append(self._list(items, [("name", 4), ("due", 1), ("risk", 1)], "risks"))
        return bands

    def _budget(self):
        money = self.facts["money"]
        if not self.options["money"] or not money:
            return []
        amount, spent = (
            dashboard_text.format_value(money[key], money["currency"], self.locale) for key in ("amount", "spent")
        )
        share = money["share"] or 0
        left = Decimal(money["amount"]) - Decimal(money["spent"])
        return [
            self._plain(
                self._facts_body(
                    (self.t("fact.budget"), amount),
                    (self.t("fact.spent"), spent),
                    (self.t("fact.left"), dashboard_text.format_value(left, money["currency"], self.locale)),
                )
            ),
            self._plain(
                {
                    "kind": "progress",
                    "ratio": min(1, share),
                    "value": self.t("spent_share", share=round(100 * share)),
                }
            ),
        ]

    def _cards(self):
        """Widgets of dashboards, narrowed to this project and the days of the report."""
        wanted = self.options["cards"]
        found = {
            card.id: card
            for card in Card.objects.filter(
                id__in=wanted, dashboard__in=dashboards.visible_to(self.user.id)
            ).select_related("dashboard")
        }
        cards = [found[id] for id in wanted if id in found and found[id].kind not in ("group", "text")]
        if not cards:
            return []
        first, last = self.options["from"], self.options["to"]
        choice = lens.Choice(period=f"{first}..{last}" if first and last else "", projects=(self.project.id,))
        shown = [card for card in cards if not self._withheld(card)]
        widgets = dashboard_pdf.widgets(self.user, shown, self.locale, choice)
        widgets += [
            {
                "width": 6,
                "title": card.title or self.t("untitled_card"),
                "note": None,
                "body": {"kind": "message", "text": self.t("card_withheld")},
            }
            for card in cards
            if self._withheld(card)
        ]
        for widget in widgets:
            widget["width"] = 12 if widget["width"] > 6 else 6
        bands, row = [], []
        for widget in widgets:
            if row and sum(each["width"] for each in row) + widget["width"] > 12:
                bands.append({"widgets": row})
                row = []
            row.append(widget)
        return [*bands, {"widgets": row}]

    def _withheld(self, card):
        """Whether the widget would tell what was left out of the report."""
        spec, options = card.spec, self.options
        measured = {measure.get("key") for measure in spec.get("measures", [])}
        if not options["money"] and (spec.get("source") == "project_budgets" or measured & MONEY_MEASURES):
            return True
        if not options["estimates"] and measured & TIME_MEASURES:
            return True
        if options["people"]:
            return False
        key = (spec.get("group_by") or {}).get("key", "")
        shows_names = card.kind == "workload" or "assignees" in spec.get("columns", ())
        return shows_names or key in PEOPLE_KEYS or key.startswith(exports.FIELD_PREFIX) and self._is_of_people(key)

    def _is_of_people(self, key):
        found = exports.asked_fields(self.user, [self.project.id], [key])
        return not found or found[0].type == "person"

    # The parts that sections are made of.

    def _plain(self, body, title=""):
        return {"widgets": [{"width": 12, "title": title, "note": None, "plain": True, "body": body}]}

    def _message(self, text):
        return self._plain({"kind": "message", "text": text})

    def _facts_body(self, *facts):
        return {"kind": "facts", "facts": [{"label": label, "value": value} for label, value in facts]}

    def _list(self, items, columns, name):
        if self.options["people"]:
            columns = [*columns, ("people", 1)]
        count, limit = items.count(), PREVIEW_TASKS // 2 if self.preview else MOST_IN_LIST
        band = self._table(list(items[:limit]), columns, self.t(f"empty.{name}"))
        if count > limit:
            band["widgets"][0]["body"]["more"] = self.t("more", count=count - limit)
        return band

    def _table(self, items, columns, empty, title=""):
        if not items:
            return self._message(empty)
        cells = self._cells(items, [name for name, _ in columns])
        fields = self.fields
        return self._plain(
            {
                "kind": "table",
                "columns": [
                    {
                        "label": exports.field_header(fields[name], self.locale)
                        if name in fields
                        else self.t(f"column.{name}"),
                        "align": "start",
                        "width": width,
                    }
                    for name, width in columns
                ],
                "rows": [[cells[item.id][name][:240] for name, _ in columns] for item in items],
                "more": None,
            },
            title,
        )

    def _cells(self, items, names):
        ids = [item.id for item in items]
        people, values = {}, {}
        if "people" in names:
            for id, name in (
                IssueAssignee.objects.filter(issue__in=ids)
                .order_by("created_at")
                .values_list("issue_id", "assignee__display_name")
            ):
                people.setdefault(id, []).append(name)
        fields = {name: self.fields[name] for name in names if name in self.fields}
        if fields:
            values = item_values.read_for(self.user.id, set(ids))
        shown = exports.shown_values(list(fields.values()), values, self.locale)
        cells = {}
        for item in items:
            finished = item.completed_at and item.completed_at.astimezone(zones.organization()).date()
            is_blocked = item.group == "blocked"
            cells[item.id] = {
                "name": item.name,
                "status": i18n.state_name(item.state.name, "", self.locale) if item.state_id else NOTHING,
                "priority": self.t(f"priority.{item.priority or 'none'}"),
                "start": self.day(item.start_date),
                "due": self.day(item.target_date),
                "finished": self.day(finished),
                "risk": self.t("risk.blocked" if is_blocked else "risk.late"),
                "people": ", ".join(people.get(item.id, ())) or NOTHING,
                "estimate": item.estimate_point.value if item.estimate_point else NOTHING,
                **{
                    name: self._text(shown(field, values.get(item.id, {}).get(str(field.id))))
                    for name, field in fields.items()
                },
            }
        return cells

    @cached_property
    def fields(self):
        """The custom fields that were chosen, by their column. One of people or money goes with the people or money."""
        found = exports.asked_fields(self.user, [self.project.id], self.options["columns"])
        return {
            f"{exports.FIELD_PREFIX}{field.id}": field
            for field in found
            if self.options["people"] or field.type != "person"
            if self.options["money"] or field.type != "money"
        }

    def _text(self, value):
        if value is None or value == "":
            return NOTHING
        if isinstance(value, datetime | date):
            return self.day(value)
        return value if isinstance(value, str) else str(exports.as_text(value))


def _months(first, last, count):
    """The days of the period in pieces of `count` months, from the first day of a month to the last of one.

    A period that fits in one piece ends with its own last month. Several pieces are all equally long, so a week is
    equally wide in each.
    """
    begin = first.replace(day=1)
    count = min(count, (last.year - first.year) * 12 + last.month - first.month + 1)
    while begin <= last:
        month = begin.month - 1 + count
        end = begin.replace(year=begin.year + month // 12, month=month % 12 + 1) - timedelta(days=1)
        yield begin, end
        begin = end + timedelta(days=1)


def _month_starts(first, last):
    start = first
    while start <= last:
        yield start
        start = (start.replace(day=1) + timedelta(days=32)).replace(day=1)


def _picture(asset):
    """A PDF holds PNG and JPEG pictures only."""
    if not asset or asset.attributes.get("type") not in dashboard_pdf.LOGO_TYPES:
        return None
    try:
        data, kind = branding.read_image(asset)
    except OSError:
        return None
    return f"data:{kind};base64,{base64.b64encode(data).decode()}"


def file_name(title):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", title).strip() or "report"
