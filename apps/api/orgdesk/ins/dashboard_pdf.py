# SPDX-License-Identifier: AGPL-3.0-only

"""A dashboard as a PDF (FR-20.12, FR-20.18, FR-20.19, design 11.17).

The numbers of each widget come from the function that gives the screen its numbers, for the person who asks, so the
file shows what their screen shows. Every word is put in the model here, in their language; the live server only
draws it (`apps/live/src/orgdesk/pdf/`).
"""

import base64
import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from django.conf import settings
from django.utils import timezone

from orgdesk.core import audit, branding, i18n
from orgdesk.core.errors import OdError
from orgdesk.core.models import OrgSettings
from orgdesk.ins import spec
from orgdesk.items.field_models import Field
from plane.utils.url import normalize_url_path

log = logging.getLogger(__name__)

SIZES = ("A4", "LETTER")
ORIENTATIONS = ("landscape", "portrait")
REPORT_TYPE = "application/vnd.orgdesk.report+json"
# Seconds the live server has to answer.
TIME_LIMIT = 30
# What one table shows, and what all tables of a dashboard show together, as the renderer takes no more.
TABLE_ROWS = 50
ALL_TABLE_ROWS = 200
MOST_GROUPS = 60
MOST_SLICES = 12
LOGO_TYPES = ("image/png", "image/jpeg")
NO_VALUE = "–"

audit.register_action("dashboard.exported", "dashboard", keys=("size", "orientation"))

# The function that gives a widget its numbers, set by `register_card_data`.
_source = []


def register_card_data(fn):
    """`fn(user, dashboard, card, filters)` returns a widget's result as `POST …/cards/{card}/data` answers it:
    `{computed_at, groups: [{key, label, values, empty_count}], scope_notice, error}`, computed with the person's own
    access. A progress widget without a target has the part and the whole as its two values. Until a function is
    registered, the PDF draws text widgets and says of the others that their numbers are not available yet."""
    _source[:] = [fn]
    return fn


def unavailable():
    return OdError("pdf_unavailable", 502, message_key="dashboards_pdf.pdf_unavailable")


def build(user, dashboard, *, size, orientation, filters):
    """The report model of one dashboard for one person."""
    locale = i18n.locale_of(user)
    zone = person_zone(user)
    cards = sorted(dashboard.cards.all(), key=lambda card: (card.layout["y"], card.layout["x"], card.created_at))
    results = {card.id: _result(user, dashboard, card, filters) for card in cards if card.kind != "text"}
    names = _field_names(cards, locale)
    rows_left = [ALL_TABLE_ROWS]
    widgets = [(card, _widget(card, results.get(card.id), locale, names, rows_left)) for card in cards]
    read_at = min((when for result in results.values() if (when := _moment(result)) is not None), default=None)
    brand = branding.current()
    return {
        "version": 1,
        "locale": locale,
        "direction": "rtl" if locale == "ar" else "ltr",
        "page": {"size": size, "orientation": orientation},
        "brand": {"name": brand.product_name, "color": brand.seed.upper(), "logo": _logo(brand)},
        "title": i18n.label(dashboard.name_en, dashboard.name_ar, locale),
        "subtitle": None,
        "meta": [
            {"label": _t("read_at", locale), "value": _when(read_at or timezone.now(), zone)},
            {"label": _t("filters", locale), "value": _filters_text(filters, locale)},
        ],
        "notes": [],
        # Filled by the renderer, so not through `i18n.t`.
        "page_label": i18n.catalogue(locale, "dashboards_pdf")["page_label"],
        "rows": [{"widgets": band} for band in _bands(widgets)],
    }


def render(model):
    """The PDF, or `502 pdf_unavailable` when the live server cannot make it."""
    if not settings.LIVE_URL:
        log.error("The dashboard PDF needs LIVE_BASE_URL")
        raise unavailable()
    try:
        answer = requests.post(
            normalize_url_path(f"{settings.LIVE_URL}/od/pdf-render"),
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


def _result(user, dashboard, card, filters):
    if not _source:
        return None
    try:
        return _source[0](user, dashboard, card, filters)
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


def _logo(brand):
    """The light logo, which suits the white page. A PDF holds PNG and JPEG pictures only."""
    logo = brand.logo_light
    if not logo or logo.attributes.get("type") not in LOGO_TYPES:
        return None
    try:
        data = branding.read_file(logo)
    except OSError:
        log.warning("The logo could not be read for the dashboard PDF")
        return None
    return f"data:{logo.attributes['type']};base64,{base64.b64encode(data).decode()}"


def _bands(widgets):
    """Rows of widgets in reading order. A widget joins the band beside it while the band is not past the twelve
    columns of the screen, so overlapping or stacked widgets come one after another."""
    bands, band, bottom, used = [], [], 0, 0
    for card, widget in widgets:
        place = card.layout
        if band and (place["y"] >= bottom or used + place["w"] > 12):
            bands.append(band)
            band, bottom, used = [], 0, 0
        band.append(widget)
        bottom, used = max(bottom, place["y"] + place["h"]), used + place["w"]
    return [*bands, band] if band else bands


def _widget(card, result, locale, names, rows_left):
    widget = {"width": card.layout["w"], "title": card.title or _t("untitled", locale), "note": None}
    if card.kind == "text":
        paragraphs = [part.strip() for part in card.spec.get("text", "").split("\n\n") if part.strip()]
        return widget | {"body": {"kind": "text", "paragraphs": paragraphs}}
    if result is None:
        return widget | {"body": _message("not_available", locale)}
    if error := result.get("error"):
        return widget | {"body": _error_body(error, locale)}
    notes = [_t("scope_notice", locale)] if result.get("scope_notice") else []
    series = _series(card.spec, locale, names)
    groups = result.get("groups") or []
    body = BODIES[card.kind](groups, series, card.spec, locale, notes, names, rows_left)
    return widget | {"note": " ".join(notes) or None, "body": body}


def _message(key, locale):
    return {"kind": "message", "text": _t(key, locale)}


def _error_body(error, locale):
    """An error that already says what is wrong is kept; a code is put in words."""
    if isinstance(error, dict) and isinstance(error.get("message"), str) and error["message"]:
        return {"kind": "message", "text": error["message"]}
    code = error if isinstance(error, str) else isinstance(error, dict) and error.get("code")
    texts = i18n.catalogue(locale, "dashboards_pdf")
    return {"kind": "message", "text": texts.get(f"error.{code}") or texts["error.failed"]}


def _number(value):
    if value is None:
        return NO_VALUE
    if isinstance(value, bool) or not isinstance(value, int | float):
        return str(value)
    if float(value).is_integer():
        return f"{value:,.0f}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _value(values, at):
    value = values[at] if at < len(values) else None
    return value if isinstance(value, int | float) and not isinstance(value, bool) else None


def _series(card_spec, locale, names):
    """What each column of numbers is, as the widget's settings say."""
    source = card_spec.get("source", "work_items")
    labels = [_measure_label(measure, source, locale, names) for measure in card_spec.get("measures", [])]
    if (combine := card_spec.get("combine")) and len(labels) == 2:
        return [_t(f"combine.{combine}", locale, first=labels[0], second=labels[1])]
    return labels


def _measure_label(measure, source, locale, names):
    if measure["fn"] == "count":
        return _t(f"count.{source}", locale)
    return _t(f"fn.{measure['fn']}", locale, field=_key_label(measure["key"], locale, names))


def _key_label(key, locale, names):
    if spec.CUSTOM.match(key):
        return names.get(key.removeprefix("customproperty_")) or _t("field_gone", locale)
    return i18n.catalogue(locale, "dashboards_pdf").get(f"key.{key}", key)


def _field_names(cards, locale):
    """The names of the custom fields that the widgets count or group by, in one query."""
    keys = set()
    for card in cards:
        keys.update(measure.get("key") or "" for measure in card.spec.get("measures", []))
        keys.add((card.spec.get("group_by") or {}).get("key") or "")
    ids = [key.removeprefix("customproperty_") for key in keys if spec.CUSTOM.match(key)]
    rows = Field.objects.filter(id__in=ids).values_list("id", "name_en", "name_ar")
    return {str(id_): i18n.label(en, ar, locale) for id_, en, ar in rows}


def _number_body(groups, series, card_spec, locale, notes, names, rows_left):
    values = groups[0].get("values", []) if groups else []
    return {"kind": "number", "value": _number(_value(values, 0)), "caption": series[0] if len(series) == 1 else None}


def _progress_body(groups, series, card_spec, locale, notes, names, rows_left):
    values = groups[0].get("values", []) if groups else []
    part = _value(values, 0)
    whole = card_spec.get("target") if card_spec.get("target") is not None else _value(values, 1)
    ratio = min(1, max(0, part / whole)) if part is not None and whole else 0
    return {"kind": "progress", "ratio": ratio, "value": _t("of", locale, part=_number(part), whole=_number(whole))}


def _shown_groups(groups, locale, notes):
    if len(groups) > MOST_GROUPS:
        notes.append(_t("first_groups", locale, shown=MOST_GROUPS, count=len(groups)))
    return groups[:MOST_GROUPS]


def _chart_body(kind):
    def body(groups, series, card_spec, locale, notes, names, rows_left):
        shown = []
        for group in _shown_groups(groups, locale, notes):
            values = [_value(group.get("values", []), at) for at in range(len(series))]
            shown.append(
                {
                    "label": _group_label(group, locale),
                    "values": [value or 0 for value in values],
                    "texts": [_number(value) for value in values],
                }
            )
        return {"kind": kind, "series": [{"label": label} for label in series], "groups": shown}

    return body


def _pie_body(groups, series, card_spec, locale, notes, names, rows_left):
    slices = [
        (_group_label(group, locale), max(0, _value(group.get("values", []), 0) or 0), group.get("values", [None])[0])
        for group in groups
    ]
    if len(slices) > MOST_SLICES:
        rest = slices[MOST_SLICES - 1 :]
        other = sum(size for _, size, _ in rest)
        slices = [*slices[: MOST_SLICES - 1], (_t("other", locale), other, other)]
    return {
        "kind": "pie",
        "slices": [{"label": label, "value": size, "text": _number(shown)} for label, size, shown in slices],
    }


def _table_body(groups, series, card_spec, locale, notes, names, rows_left):
    key = (card_spec.get("group_by") or {}).get("key") or ""
    columns = [{"label": _key_label(key, locale, names), "align": "start"}]
    columns += [{"label": label, "align": "end"} for label in series]
    shown = groups[: min(TABLE_ROWS, rows_left[0])]
    rows_left[0] -= len(shown)
    rows = [
        [_group_label(group, locale), *(_number(_value(group.get("values", []), at)) for at in range(len(series)))]
        for group in shown
    ]
    more = _t("more_rows", locale, count=len(groups) - len(shown)) if len(groups) > len(shown) else None
    return {"kind": "table", "columns": columns, "rows": rows, "more": more}


def _group_label(group, locale):
    label = group.get("label")
    return str(label) if label not in (None, "") else _t("no_value", locale)


BODIES = {
    "number": _number_body,
    "progress": _progress_body,
    "bar": _chart_body("bar"),
    "line": _chart_body("line"),
    "pie": _pie_body,
    "table": _table_body,
}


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
