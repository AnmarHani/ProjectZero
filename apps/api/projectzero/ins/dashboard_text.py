# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Plain text for a dashboard export. Only the current report supplies widget values."""

import re
from decimal import ROUND_HALF_UP, Decimal, localcontext

from projectzero.core import i18n
from projectzero.items import money
from projectzero.items.formula.text import plural
from projectzero.proj.tpl.answers import MONTHS

NO_VALUE = "–"
_ID = r"(?i:[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})"
# Document links require a fresh page permission check in the app. Print no stored identifiers or names.
VARIABLE = re.compile(r"(?<!{){{(dashboard|today|viewer|widget:%s|doc:%s:%s)}}(?!})" % (_ID, _ID, _ID))
# Intl uses the ISO code when the viewer's locale has no currency symbol.
CURRENCY = {
    "AUD": "A$",
    "BRL": "R$",
    "CAD": "CA$",
    "CNY": "CN¥",
    "EUR": "€",
    "GBP": "£",
    "HKD": "HK$",
    "ILS": "₪",
    "INR": "₹",
    "JPY": "¥",
    "KRW": "₩",
    "MXN": "MX$",
    "NZD": "NZ$",
    "PHP": "₱",
    "TWD": "NT$",
    "USD": "$",
    "VND": "₫",
    "XAF": "FCFA",
    "XCD": "EC$",
    "XCG": "Cg.",
    "XOF": "F\u202fCFA",
    "XPF": "CFPF",
}
AR_CURRENCY = CURRENCY | {
    "AED": "د.إ.",
    "AUD": "AU$",
    "BHD": "د.ب.",
    "DZD": "د.ج.",
    "EGP": "ج.م.",
    "GBP": "UK£",
    "IQD": "د.ع.",
    "IRR": "ر.إ.",
    "JOD": "د.أ.",
    "JPY": "JP¥",
    "KWD": "د.ك.",
    "LBP": "ل.ل.",
    "LYD": "د.ل.",
    "MAD": "د.م.",
    "MRU": "أ.م.",
    "OMR": "ر.ع.",
    "PHP": "PHP",
    "QAR": "ر.ق.",
    "SAR": "ر.س.",
    "SDG": "ج.س.",
    "SYP": "ل.س.",
    "THB": "฿",
    "TND": "د.ت.",
    "USD": "US$",
    "YER": "ر.ي.",
}


def format_value(value, unit, locale):
    """Mirror series.ts. Keep decimal digits until the final rounding step, including three-place currencies."""
    if value is None or value == "":
        return NO_VALUE
    number = Decimal(str(value))
    if unit == "hours" and abs(minutes := (number * 60).quantize(Decimal(1), rounding=ROUND_HALF_UP)) < 60:
        number, unit = minutes, "minutes"
    currency = unit and re.fullmatch("[A-Z]{3}", unit)
    places = money.decimals(unit) if currency else 2
    with localcontext() as context:
        context.rounding = ROUND_HALF_UP
        digits = f"{abs(number):,.{places}f}"
    sign = ("\u200e-" if locale == "ar" else "-") if number < 0 and Decimal(digits.replace(",", "")) else ""
    if currency:
        if locale == "ar":
            symbol = AR_CURRENCY.get(unit, unit)
            end = "\u200f" if symbol.endswith(".") else ""
            return f"\u200f{sign}{digits}\u00a0{symbol}{end}"
        symbol = CURRENCY.get(unit, unit)
        gap = "\u00a0" if symbol[-1].isalpha() else ""
        return f"{sign}{symbol}{gap}{digits}"
    shown = sign + digits.rstrip("0").rstrip(".")
    if unit in ("minutes", "hours", "days"):
        rounded = Decimal(digits.replace(",", ""))
        form = plural(int(rounded)) if rounded == int(rounded) else "other"
        spelled = i18n.t(f"dashboards_pdf.{unit}.{form}", locale, n=shown)
        return sign + spelled if locale == "en" and form in ("one", "two") else spelled
    return shown


def total(result, locale):
    if not result or result.get("error") or not (row := result.get("total")):
        return NO_VALUE
    if combined := result.get("combined"):
        return format_value(row.get("combined"), combined.get("unit"), locale)
    if not row.get("values"):
        return NO_VALUE
    return format_value(row["values"][0], result["measures"][0].get("unit"), locale)


def variables(title, viewer, today, results, locale):
    month = MONTHS[locale][today.month - 1]
    date = f"{month} {today.day}, {today.year}" if locale == "en" else f"{today.day} {month} {today.year}"
    return {
        "dashboard": title,
        "viewer": viewer,
        "today": date,
        **{
            f"widget:{key}": total(result, locale)
            for key, result in results.items()
            if result.get("kind") not in ("task_list", "calendar")
        },
    }


def paragraphs(template, values):
    """Single pass, so a name that looks like a variable stays literal."""
    text = VARIABLE.sub(lambda match: values.get(match[1].lower(), NO_VALUE), template)
    # Expansion can exceed the renderer's 5,000 UTF-16 code units or its 200 paragraphs.
    encoded = text.encode("utf-16-le")
    if len(encoded) > 10_000:
        text = encoded[:9998].decode("utf-16-le", errors="ignore") + "…"
    return [part.strip() for part in text.split("\n\n", 199) if part.strip()]
