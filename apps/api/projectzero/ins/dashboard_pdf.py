# SPDX-License-Identifier: AGPL-3.0-only

"""A dashboard as a PDF.

The numbers of each widget come from the function that gives the screen its numbers, for the person who asks, so the
file shows what their screen shows. Every word is put in the model here, in their language; the live server only
draws it (`apps/live/src/projectzero/pdf/`).
"""

import base64
import json
import logging
import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import requests
from django.conf import settings
from django.utils import timezone

from projectzero.core import audit, branding, i18n
from projectzero.core.errors import PzError
from projectzero.core.models import OrgSettings
from projectzero.ins import cards, comparison, dashboard_text, kinds_more, lens, planning, spec, titles
from plane.utils.url import normalize_url_path

log = logging.getLogger(__name__)

SIZES = ("A4", "LETTER")
ORIENTATIONS = ("landscape", "portrait")
REPORT_TYPE = "application/vnd.projectzero.report+json"
# Seconds the live server has to answer.
TIME_LIMIT = 30
# What one table shows, and what all tables of a dashboard show together, as the renderer takes no more.
TABLE_ROWS = 50
ALL_TABLE_ROWS = 200
MOST_GROUPS = 60
# More parts than this are bars on the screen too.
MOST_SLICES = 5
LOGO_TYPES = ("image/png", "image/jpeg")

audit.register_action("dashboard.exported", "dashboard", keys=("size", "orientation"))


def unavailable():
    return PzError("pdf_unavailable", 502, message_key="dashboards_pdf.pdf_unavailable")


def build(user, dashboard, *, size, orientation, filters, months=None, choice=lens.NOTHING):
    """The report model of one dashboard for one person."""
    locale = i18n.locale_of(user)
    zone = person_zone(user)
    title = i18n.label(dashboard.name_en, dashboard.name_ar, locale)
    ordered = list(_in_sections(dashboard.cards.all()))
    results = {
        card.id: _result(user, card, filters, (months or {}).get(str(card.id)), choice)
        for card in ordered
        if card.kind not in ("text", "group")
    }
    now = timezone.now()
    read_at = min((when for result in results.values() if (when := _moment(result)) is not None), default=now)
    variables = dashboard_text.variables(title, user.display_name, now.astimezone(zone).date(), results, locale)
    # Reserve the fixed rows before long tables spend the renderer's row allowance.
    fixed_rows = sum(
        (4 if result.get("comparison") else 1)
        if len(result.get("measures", [])) == 2 and not result.get("combined")
        else 0
        for card in ordered
        if card.kind == "number" and (result := results.get(card.id))
    )
    rows_left = [ALL_TABLE_ROWS - fixed_rows]
    widgets = [(card, _widget(card, results.get(card.id), locale, variables, rows_left)) for card in ordered]
    brand = branding.current()
    return {
        "version": 1,
        "locale": locale,
        "direction": "rtl" if locale == "ar" else "ltr",
        "page": {"size": size, "orientation": orientation},
        "brand": {"name": brand.product_name, "color": brand.seed.upper(), "logo": logo(brand)},
        "title": title,
        "subtitle": None,
        "meta": [
            {"label": _t("read_at", locale), "value": _when(read_at, zone)},
            *_chosen(choice, locale),
            {"label": _t("filters", locale), "value": _filters_text(filters, locale)},
        ],
        "notes": [],
        # Filled by the renderer, so not through `i18n.t`.
        "page_label": i18n.catalogue(locale, "dashboards_pdf")["page_label"],
        "rows": [{"widgets": band} for band in _bands(widgets)],
    }


def widgets(user, cards, locale, choice):
    """Single widgets for another PDF, such as a report about a project."""
    rows_left = [ALL_TABLE_ROWS]
    found = [(card, _result(user, card, card.dashboard.filters, None, choice)) for card in cards]
    return [_widget(card, result, locale, {}, rows_left) for card, result in found]


def render(model):
    """The PDF, or `502 pdf_unavailable` when the live server cannot make it."""
    if not settings.LIVE_URL:
        log.error("The dashboard PDF needs LIVE_BASE_URL")
        raise unavailable()
    try:
        answer = requests.post(
            normalize_url_path(f"{settings.LIVE_URL}/pz/pdf-render"),
            data=json.dumps(model, ensure_ascii=False).encode(),
            headers={"Content-Type": REPORT_TYPE, "live-server-secret-key": settings.LIVE_SERVER_SECRET_KEY or ""},
            timeout=TIME_LIMIT,
        )
    except requests.RequestException as error:
        log.warning("The live server did not make the dashboard PDF: %s", error)
        raise unavailable() from error
    if answer.status_code != 200 or not answer.content.startswith(b"%PDF"):
        log.warning("The live server answered %s to the dashboard PDF: %s", answer.status_code, answer.text[:500])
        raise unavailable()
    return answer.content


def person_zone(user):
    """The clock of the person who asks, or the organization's."""
    for name in (getattr(user, "user_timezone", None), OrgSettings.get().timezone, "UTC"):
        try:
            return ZoneInfo(name)
        except (KeyError, ValueError, TypeError):
            continue
    return ZoneInfo("UTC")


def _t(key, locale, **params):
    return i18n.t(f"dashboards_pdf.{key}", locale, **params)


def _compute(user, card, filters, **chosen):
    # The export toolbar already combines the saved and visit filters.
    return cards.compute(card.kind, card.spec, user.id, filters, **chosen)


def _result(user, card, filters, month, choice):
    chosen = {} if choice == lens.NOTHING else {"choice": choice}
    if month and card.kind == "calendar":
        chosen["month"] = month
    try:
        return _compute(user, card, filters, **chosen)
    except Exception:
        # One widget that fails says so; the others are still drawn.
        log.exception("The numbers of widget %s could not be read for the PDF", card.id)
        return {"error": "failed", "groups": []}


def _moment(result):
    when = result and result.get("computed_at")
    if isinstance(when, str):
        try:
            when = datetime.fromisoformat(when)
        except ValueError:
            return None
    return when if isinstance(when, datetime) else None


def _when(moment, zone):
    return moment.astimezone(zone).strftime("%Y-%m-%d %H:%M")


def logo(brand):
    """The light logo, which suits the white page. A PDF holds PNG and JPEG pictures only."""
    # The name stands beside it, so our own is the sign alone.
    logo = brand.logo_light or branding.OWN_MARK
    if logo is brand.logo_light and logo.attributes.get("type") not in LOGO_TYPES:
        return None
    try:
        data, kind = branding.read_image(logo)
    except OSError:
        log.warning("The logo could not be read for the dashboard PDF")
        return None
    return f"data:{kind};base64,{base64.b64encode(data).decode()}"


def _in_sections(rows):
    """Each section has its own grid. Always export every member, even when the reader folded its section."""
    ordered = sorted(rows, key=lambda card: (card.layout["y"], card.layout["x"], card.created_at))
    groups = [card for card in ordered if card.kind == "group"]
    owner = {member: group.id for group in groups for member in group.spec["members"]}
    sections = {group.id: [] for group in groups}
    for card in ordered:
        if card.kind != "group":
            if section := owner.get(str(card.id)):
                sections[section].append(card)
            else:
                yield card
    for group in groups:
        yield group
        yield from sections[group.id]


def _bands(widgets):
    """Rows of widgets in reading order. A widget joins the band beside it while the band is not past the twelve
    columns of the screen, so overlapping or stacked widgets come one after another."""
    bands, band, bottom, used = [], [], 0, 0
    for card, widget in widgets:
        place = card.layout
        if band and (place["y"] >= bottom or used + widget["width"] > 12):
            bands.append(band)
            band, bottom, used = [], 0, 0
        band.append(widget)
        bottom, used = max(bottom, place["y"] + place["h"]), used + widget["width"]
    return [*bands, band] if band else bands


def _widget(card, result, locale, variables, rows_left):
    widget = {"width": card.layout["w"], "title": card.title or _t("untitled", locale), "note": None}
    if card.kind == "group":
        return widget | {"width": 12, "body": {"kind": "text", "paragraphs": []}}
    if card.kind == "text":
        widget["title"] = card.title or _t("text", locale)
        paragraphs = dashboard_text.paragraphs(card.spec["text"], variables)
        return widget | {"body": {"kind": "text", "paragraphs": paragraphs}}
    if not result or card.kind not in (
        "progress",
        "number",
        "bar",
        "line",
        "table",
        "pie",
        "task_list",
        "calendar",
        "goal",
        *spec.PLANNING,
    ):
        return widget | {"body": _error_body("failed", locale)}
    if error := result.get("error"):
        return widget | {"body": _error_body(error, locale)}
    notes = [_t("scope_notice", locale)] if result.get("scope_notice") else []
    if history := result.get("history"):
        notes.append(history["note"])
    if result.get("report_note"):
        notes.append(result["report_note"])
    labels = [measure["label"] for measure in result["measures"]]
    units = [measure["unit"] for measure in result["measures"]]
    groups = result["groups"]
    if (op := card.spec.get("combine")) and card.kind != "progress":
        labels = [_t(f"title.combine.{op}", locale, first=labels[0], second=labels[1])]
        units = [result["combined"]["unit"]]
        groups = [group | {"values": [group["combined"]]} for group in groups]

    if not card.title:
        widget["title"] = titles.of(card, result, locale)
    if result.get("comparison") and len(labels) == 2:
        body = _comparison_body(result, labels, units, locale)
    elif card.kind == "timeline":
        body = _timeline_body(result, locale, notes)
    elif card.kind == "workload":
        headers, rows = planning.table(result, locale)
        body = _rows_body(headers, rows, rows_left, len(rows), locale)
    elif card.kind == "number" and len(labels) == 2:
        body = {
            "kind": "table",
            "columns": [{"label": label, "align": "end"} for label in labels],
            "rows": [_texts(result["total"], units, locale)],
            "more": None,
        }
    elif card.kind == "number":
        body = {"kind": "number", "value": dashboard_text.total(result, locale), "caption": labels[0]}
        if result.get("comparison"):
            body["change"] = _change_text(result["comparison"], units[0], locale)
    elif card.kind == "task_list":
        headers, rows = kinds_more.list_table(result, locale)
        body = _rows_body(headers, rows, rows_left, result["total"]["count"], locale)
    elif card.kind == "calendar":
        header = result.get("group_label") or i18n.catalogue(locale, "dashboards_pdf").get(
            "key." + card.spec["date_key"], _t("field_gone", locale)
        )
        body = _table_body(groups, labels, units, locale, header, rows_left)
    elif card.kind in ("progress", "goal"):
        body = _progress_body(result["total"]["values"], card.spec.get("target"), locale)
    elif card.kind == "table":
        key = card.spec["group_by"]["key"]
        header = result.get("group_label") or i18n.catalogue(locale, "dashboards_pdf").get(
            f"key.{key}", _t("field_gone", locale)
        )
        total = None
        if card.spec["source"] == "approval_steps" and key == "approval_target_state":
            # The total is the denominator of the deadline outcome report.
            values = [result["total"]["combined"]] if result.get("combined") else result["total"]["values"]
            total = {"label": i18n.t("dashboards.csv.total", locale), "values": values}
        body = _table_body(groups, labels, units, locale, header, rows_left, total=total)
    elif card.kind == "pie" and len(groups) <= MOST_SLICES:
        body = _pie_body(groups, units[0], locale)
    else:
        if len(labels) == 1 and any("previous" in group for group in groups):
            # The same line of the period before, as on the screen.
            labels, units = [labels[0], _t("before", locale)], units * 2
            groups = [group | {"values": [*group["values"], *group.get("previous", [None])]} for group in groups]
        body = _chart_body("line" if card.kind == "line" else "bar", groups, labels, units, locale, notes)
    return widget | {"note": " ".join(notes) or None, "body": body}


def _rows_body(headers, rows, rows_left, count, locale):
    shown = rows[: max(0, rows_left[0])]
    rows_left[0] -= len(shown)
    remaining = max(0, count - len(shown))
    return {
        "kind": "table",
        "columns": [{"label": label, "align": "start"} for label in headers],
        "rows": [[cell[:240] for cell in row] for row in shown],
        "more": _t("more_rows", locale, count=remaining) if remaining else None,
    }


def _timeline_body(result, locale, notes):
    first, last = (date.fromisoformat(result[key]) for key in ("from", "to"))
    span = (last - first).days + 1

    def at(day, after=0):
        return min(1, max(0, ((date.fromisoformat(day) - first).days + after) / span))

    if result["undated"]:
        notes.append(_t("undated", locale, count=result["undated"]))
    return {
        "kind": "timeline",
        "from": result["from"],
        "to": result["to"],
        "today": {"at": at(result["today"]), "label": _t("today", locale)}
        if result["from"] <= result["today"] <= result["to"]
        else None,
        "bars": [
            {
                "label": bar["label"][:240],
                "text": f"{bar['start']} – {bar['end']}",
                "start": at(bar["start"]),
                "end": at(bar["end"], 1),
                "done": bar["done"] / bar["total"] if bar["total"] else 0,
            }
            for bar in result["bars"]
        ],
    }


def _change_text(periods, unit, locale):
    """In words and with its sign, since a file has no arrow to point at."""
    [change] = periods["changes"]
    days = comparison.range_label(periods["previous"])
    if change["absolute"] is None:
        return _t("change_unknown", locale, days=days)
    absolute = Decimal(change["absolute"])
    if not absolute:
        return _t("change_none", locale, days=days)
    text = dashboard_text.format_value(abs(absolute), unit, locale)
    if change["relative"] is not None:
        text = f"{text} ({abs(Decimal(change['relative'])):.0%})"
    return _t("change_more" if absolute > 0 else "change_less", locale, value=text, days=days)


def _chosen(choice, locale):
    """What was chosen above the dashboard. Projects and people are counted here and never named."""
    lines = []
    if choice.period:
        first, last = lens.days(choice.period)
        lines.append({"label": _t("period", locale), "value": f"{first.isoformat()} – {last.isoformat()}"})
    for name in ("projects", "people"):
        if chosen := getattr(choice, name):
            lines.append({"label": _t(name, locale), "value": str(len(chosen))})
    return lines


def _comparison_body(result, labels, units, locale):
    periods = result["comparison"]
    columns = [{"label": comparison.date_label(periods, locale), "align": "start"}]
    columns.extend({"label": label, "align": "end"} for label in labels)
    rows = []
    for key, total in (("current", result["total"]), ("previous", periods["previous"]["total"])):
        values = [total["combined"]] if result.get("combined") else total["values"]
        rows.append([comparison.range_label(periods[key]), *_texts({"values": values}, units, locale)])
    absolute = [change["absolute"] for change in periods["changes"]]
    rows.append([i18n.t("dashboards.compare.absolute", locale), *_texts({"values": absolute}, units, locale)])
    relative = [change["relative"] for change in periods["changes"]]
    rows.append(
        [
            i18n.t("dashboards.compare.relative", locale),
            *[f"{Decimal(value):.2%}" if value is not None else dashboard_text.NO_VALUE for value in relative],
        ]
    )
    return {"kind": "table", "columns": columns, "rows": rows, "more": None}


def _error_body(error, locale):
    """An error that already says what is wrong is kept; a code is put in words."""
    if isinstance(error, dict) and isinstance(error.get("message"), str) and error["message"]:
        return {"kind": "message", "text": error["message"]}
    code = error if isinstance(error, str) else isinstance(error, dict) and error.get("code")
    texts = i18n.catalogue(locale, "dashboards_pdf")
    return {"kind": "message", "text": texts.get(f"error.{code}") or texts["error.failed"]}


def _progress_body(values, target, locale):
    part = values[0]
    whole = target if target is not None else values[1]
    ratio = min(1, max(0, float(part) / float(whole))) if part is not None and whole and float(whole) else 0
    value = _t(
        "of",
        locale,
        part=dashboard_text.format_value(part, None, locale),
        whole=dashboard_text.format_value(whole, None, locale),
    )
    return {"kind": "progress", "ratio": ratio, "value": value}


def _texts(group, units, locale):
    return [
        dashboard_text.format_value(value, unit, locale) for value, unit in zip(group["values"], units, strict=True)
    ]


def _chart_body(kind, groups, labels, units, locale, notes):
    if len(groups) > MOST_GROUPS:
        notes.append(_t("first_groups", locale, shown=MOST_GROUPS, count=len(groups)))
    shown = [
        {
            "label": _group_label(group, locale),
            "values": [float(value or 0) for value in group["values"]],
            "texts": _texts(group, units, locale),
            **_colour(group),
        }
        for group in groups[:MOST_GROUPS]
    ]
    return {"kind": kind, "series": [{"label": label} for label in labels], "groups": shown}


def _pie_body(groups, unit, locale):
    return {
        "kind": "pie",
        "slices": [
            {
                "label": _group_label(group, locale),
                "value": max(0, float(group["values"][0] or 0)),
                "text": dashboard_text.format_value(group["values"][0], unit, locale),
                **_colour(group),
            }
            for group in groups
        ],
    }


def _colour(group):
    """The colour that a status, a priority or a label has everywhere."""
    colour = group.get("color")
    return {"color": colour} if colour and re.fullmatch("#[0-9a-fA-F]{6}", colour) else {}


def _table_body(groups, labels, units, locale, header, rows_left, *, total=None):
    columns = [{"label": header, "align": "start"}]
    columns += [{"label": label, "align": "end"} for label in labels]
    limit = max(0, min(TABLE_ROWS, rows_left[0]))
    include_total = total is not None and limit > 0
    shown = groups[: limit - include_total]
    rows_left[0] -= len(shown) + include_total
    rows = [[_group_label(group, locale), *_texts(group, units, locale)] for group in shown]
    if include_total:
        rows.append([_group_label(total, locale), *_texts(total, units, locale)])
    more = _t("more_rows", locale, count=len(groups) - len(shown)) if len(groups) > len(shown) else None
    return {"kind": "table", "columns": columns, "rows": rows, "more": more}


def _group_label(group, locale):
    label = group.get("label")
    return str(label) if label not in (None, "") else _t("no_value", locale)


def _filters_text(tree, locale):
    """How many conditions narrow the numbers. Their wording is the filter bar's."""
    count = _conditions(tree)
    return _t("filter_count", locale, count=count) if count else _t("no_filters", locale)


def _conditions(tree):
    if isinstance(tree, list):
        return sum(_conditions(each) for each in tree)
    if not isinstance(tree, dict):
        return 0
    return sum(_conditions(value) if key in ("and", "or", "not") else 1 for key, value in tree.items())
