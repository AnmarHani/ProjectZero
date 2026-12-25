# SPDX-License-Identifier: AGPL-3.0-only

"""The kinds of value a formula works with, and which fields and built-ins it may read.

A type is written into the tree as a short string: `number`, `money:SAR`, `date`, `datetime`, `checkbox`, `text` or
`option`, so that a stored tree says what each of its parts gives without being checked again.
"""

from dataclasses import dataclass

NUMBER = "number"
MONEY = "money"
DATE = "date"
DATETIME = "datetime"
CHECKBOX = "checkbox"
TEXT = "text"
OPTION = "option"
# A length of time such as `2 weeks`, only in the template dialect and only after `+` or `-`.
DURATION = "duration"
KINDS = (NUMBER, MONEY, DATE, DATETIME, CHECKBOX, TEXT, OPTION, DURATION)


@dataclass(frozen=True)
class Type:
    kind: str
    currency: str | None = None

    def __str__(self):
        return f"{MONEY}:{self.currency}" if self.kind == MONEY else self.kind

    @classmethod
    def parse(cls, text):
        kind, _, currency = text.partition(":")
        if kind not in KINDS or bool(currency) != (kind == MONEY):
            raise ValueError(text)
        return cls(kind, currency or None)

    @property
    def is_amount(self):
        """A number or money: what arithmetic takes."""
        return self.kind in (NUMBER, MONEY)

    @property
    def is_day(self):
        """A date or a date with a time."""
        return self.kind in (DATE, DATETIME)


T_NUMBER = Type(NUMBER)
T_DATE = Type(DATE)
T_DATETIME = Type(DATETIME)
T_CHECKBOX = Type(CHECKBOX)
T_TEXT = Type(TEXT)
T_OPTION = Type(OPTION)
T_DURATION = Type(DURATION)


def money(currency):
    return Type(MONEY, currency)


# How each type of custom field is read. Labels, people, files and relations hold several things or point at
# something, so they give no single value to calculate with.
_BY_FIELD_TYPE = {
    "number": T_NUMBER,
    "rating": T_NUMBER,
    "progress": T_NUMBER,
    "date": T_DATE,
    "datetime": T_DATETIME,
    "checkbox": T_CHECKBOX,
    "text": T_TEXT,
    "long_text": T_TEXT,
    "link": T_TEXT,
    "email": T_TEXT,
    "phone": T_TEXT,
    "dropdown": T_OPTION,
}


def of_field(field_type, config, default_currency):
    """What a formula reads from a field of this type, or None when a formula may not read it.

    A money field without a currency of its own uses the organization's. Another formula gives the type its result
    was saved with, which `config` holds as `result_type`.
    """
    config = config or {}
    if field_type == "money":
        return money(config.get("currency") or default_currency)
    if field_type == "formula":
        saved = config.get("result_type")
        try:
            return Type.parse(saved) if saved else None
        except ValueError:
            return None
    return _BY_FIELD_TYPE.get(field_type)


@dataclass(frozen=True)
class Builtin:
    """An input every work item has. Its names are the texts `input.<key>` in both languages."""

    key: str
    type: Type
    # The values of an option, each with the words a formula may compare it with.
    options: tuple = ()


# Plane's priorities, and the six status groups under Plane's keys for them.
PRIORITIES = ("urgent", "high", "medium", "low", "none")
STATUS_GROUPS = ("backlog", "unstarted", "started", "blocked", "completed", "cancelled")

BUILTINS = {
    builtin.key: builtin
    for builtin in (
        Builtin("start_date", T_DATE),
        Builtin("due_date", T_DATE),
        Builtin("estimate", T_NUMBER),
        Builtin("logged_time", T_NUMBER),
        Builtin("estimated_time", T_NUMBER),
        Builtin("priority", T_OPTION, PRIORITIES),
        Builtin("status_group", T_OPTION, STATUS_GROUPS),
    )
}
