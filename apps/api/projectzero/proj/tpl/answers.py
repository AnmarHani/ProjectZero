# SPDX-License-Identifier: AGPL-3.0-only

"""The answers to a template's variables: cleaned against their kind, and written into a text.

An answer comes either as a value (`cells: "values"`, from the window that uses a template) or as the text a person
typed into a cell of the table for many (`cells: "text"`). Both end as the same Python value: `str` for text, `Decimal`
for a number or an amount, `date`, a person's ID as `str`, an option's key, or `bool`.
"""

import re
import unicodedata
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.utils.html import escape

from projectzero.core import i18n
from projectzero.items import money
from projectzero.items.formula import kinds
from projectzero.proj.tpl.payload import IN_TEXT

TEXT_LENGTH = 255
LONG_TEXT_LENGTH = 5000
YES = {"yes", "true", "1", "نعم"}
NO = {"no", "false", "0", "لا"}
MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "ar": [
        "يناير",
        "فبراير",
        "مارس",
        "أبريل",
        "مايو",
        "يونيو",
        "يوليو",
        "أغسطس",
        "سبتمبر",
        "أكتوبر",
        "نوفمبر",
        "ديسمبر",
    ],
}
# Month names as people type them, in either language, with the full English names.
_MONTH_WORDS = {
    **{name.lower(): n for names in MONTHS.values() for n, name in enumerate(names, start=1)},
    **{
        name.lower(): n
        for n, name in enumerate(
            ("January February March April May June July August September October November December").split(),
            start=1,
        )
    },
    "ابريل": 4,
    "إبريل": 4,
    "اكتوبر": 10,
}


class Wrong(Exception):
    """The answer does not fit the variable."""


def western(text):
    """Arabic and Persian digits as Latin ones, and the Arabic decimal and thousands marks as `.` and `,`."""
    text = "".join(str(unicodedata.digit(char)) if char.isdigit() else char for char in text)
    return text.replace("٫", ".").replace("٬", ",").replace("،", ",")


def clean(variable, raw, *, typed=False, people=None):
    """The value of one answer, None when it is empty, or `Wrong`. `people` finds a person by what was typed: an
    email address or a name that exactly one active person has, and gives their ID or None."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    type_ = variable.get("type")
    match type_:
        case "text" | "long_text":
            if not isinstance(raw, str):
                raise Wrong
            if len(raw) > (TEXT_LENGTH if type_ == "text" else LONG_TEXT_LENGTH):
                raise Wrong
            return raw
        case "number" | "money":
            value = _number(raw, typed)
            if type_ == "money":
                places = money.decimals(variable.get("currency", ""))
                value = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
            return value
        case "date":
            return _date(raw, typed)
        case "yes_no":
            if isinstance(raw, bool):
                return raw
            if typed and isinstance(raw, str) and raw.strip().lower() in YES | NO:
                return raw.strip().lower() in YES
            raise Wrong
        case "choice":
            return _choice(variable, raw, typed)
        case "person":
            if typed and people is not None and isinstance(raw, str):
                found = people(raw.strip())
                if found is None:
                    raise Wrong
                return str(found)
            if isinstance(raw, str) and re.fullmatch(r"[0-9a-fA-F-]{36}", raw):
                return raw.lower()
            raise Wrong
    raise Wrong


def month(word):
    """The number of a month by its name in either language, or None."""
    return _MONTH_WORDS.get(word.lower())


def _number(raw, typed):
    if isinstance(raw, bool):
        raise Wrong
    text = western(str(raw)).strip()
    if typed:
        text = text.replace(",", "")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise Wrong from None
    if not value.is_finite():
        raise Wrong
    return value


def _date(raw, typed):
    if not isinstance(raw, str):
        raise Wrong
    text = " ".join(western(raw).split())
    try:
        return date.fromisoformat(text)
    except ValueError:
        if not typed:
            raise Wrong from None
    try:
        if match := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text):
            return date(int(match[3]), int(match[2]), int(match[1]))
        if match := re.fullmatch(r"(\d{1,2}) ([^\s,]+),? (\d{4})", text):
            if found := month(match[2]):
                return date(int(match[3]), found, int(match[1]))
    except ValueError:
        pass
    raise Wrong


def _choice(variable, raw, typed):
    if not isinstance(raw, str):
        raise Wrong
    source = variable.get("options_from")
    if source == "priority":
        keys = {key: key for key in kinds.PRIORITIES}
    elif isinstance(source, dict):
        # The options of a dropdown field are checked against the field when the answer is used.
        return raw
    else:
        keys = {option["key"]: option for option in variable.get("options") or []}
    if raw in keys:
        return raw
    if typed:
        wanted = raw.strip().lower()
        for key, option in keys.items():
            names = option.get("name", {}) if isinstance(option, dict) else {}
            if wanted in {key.lower(), *(name.strip().lower() for name in names.values() if name)}:
                return key
    raise Wrong


def day(value, locale):
    """`19 Jan 2027`, `19 يناير 2027`."""
    return f"{value.day} {MONTHS['ar' if locale == 'ar' else 'en'][value.month - 1]} {value.year}"


def _grouped(value, places=None):
    if places is not None:
        value = value.quantize(Decimal(1).scaleb(-places))
    sign, text = ("-", str(-value)) if value < 0 else ("", format(value, "f"))
    whole, _, part = text.partition(".")
    whole = f"{int(whole):,}"
    if places is None:
        part = part.rstrip("0")
    return sign + whole + (f".{part}" if part else "")


def shown(variable, value, locale, names):
    """How an answer reads in a title or a description: in the language of whoever uses the template. `names(id)`
    gives a person's display name."""
    if value is None:
        return ""
    match variable.get("type"):
        case "number":
            return _grouped(value)
        case "money":
            currency = variable.get("currency", "")
            return f"{_grouped(value, money.decimals(currency))} {currency}"
        case "date":
            return day(value, locale)
        case "yes_no":
            return i18n.t("templates.plan.yes" if value else "templates.plan.no", locale)
        case "person":
            return names(value) or ""
        case "choice":
            for option in variable.get("options") or []:
                if option.get("key") == value:
                    names_of = option.get("name") or {}
                    return i18n.label(names_of.get("en", ""), names_of.get("ar", ""), locale) or value
            return value
    return str(value)


def filled(text, read, *, html=False):
    """A text with each `{{…}}` replaced by what `read(inside)` gives. A value is never read a second time, so a name
    such as `{{x}}` typed into a cell stays those five characters."""
    if not text:
        return text

    def one(match):
        value = read(match[1].strip())
        return escape(value) if html else value

    return re.sub(IN_TEXT, one, text)


def as_json(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, date | datetime):
        return value.isoformat()
    return value
