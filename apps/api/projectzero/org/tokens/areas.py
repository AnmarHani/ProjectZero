# SPDX-License-Identifier: AGPL-3.0-only

"""What a token may be used for. Every address in `v1.py` belongs to one area or to several.

An area never gives more than the person has. "write" includes "read".
"""

from projectzero.core import by_token, i18n
from projectzero.core.by_token import READ, WRITE
from projectzero.core.errors import Refused

LEVELS = (READ, WRITE)
AREAS = (
    "work",
    "docs",
    "requests",
    "approvals",
    "forms",
    "dashboards",
    "time",
    "meetings",
    "templates",
    "automations",
    "clients",
    "people",
    "access",
    "personal",
    "files",
    "organization",
    "audit",
)
# Nothing in it can be changed.
READ_ONLY = {"audit"}


def shown(locale):
    return [
        {
            "area": area,
            "name": i18n.t(f"tokens.areas.{area}.name", locale),
            "about": i18n.t(f"tokens.areas.{area}.about", locale),
            "levels": [READ] if area in READ_ONLY else list(LEVELS),
        }
        for area in AREAS
    ]


def require(wanted, level=READ):
    """Refuse a token that was not given all of these areas. Whoever is signed in needs none."""
    if all(by_token.allows(area, level) for area in wanted):
        return
    locale = i18n.current_locale()
    names = [i18n.t(f"tokens.may_{level}", locale, area=i18n.t(f"tokens.areas.{area}.name", locale)) for area in wanted]
    needed = ("، " if locale == "ar" else ", ").join(names)
    details = {"areas": dict.fromkeys(wanted, level), "needed": needed}
    raise Refused("area_not_given", details, message_key="tokens.area_not_given")


def logged(areas):
    return [f"{area}.{level}" for area, level in sorted(areas.items())]
