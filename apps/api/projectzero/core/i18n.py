# SPDX-License-Identifier: AGPL-3.0-only

import json
from functools import lru_cache
from pathlib import Path

import crum

LOCALES = ("en", "ar")
LOCALE_DIR = Path(__file__).resolve().parent.parent / "locale"


@lru_cache(maxsize=None)
def catalogue(locale, feature):
    return json.loads((LOCALE_DIR / locale / f"{feature}.json").read_text(encoding="utf-8"))


def t(key, locale=None, **params):
    """Text for `<feature>.<name>` from `projectzero/locale/<locale>/<feature>.json`."""
    feature, name = key.split(".", 1)
    return catalogue(locale or current_locale(), feature)[name].format(**params)


def label(en, ar, locale):
    """A name that people typed in both languages, falling back to the one that was filled in."""
    return (ar or en) if locale == "ar" else (en or ar)


def name(en, ar, locale):
    """Such a name as the web gets it."""
    return {"en": en, "ar": ar, "label": label(en, ar, locale)}


def state_name(name, name_ar, locale):
    """The states that Plane gives to each new project have no Arabic name of their own, but ours is known."""
    return label(name, name_ar or catalogue("ar", "states").get(name, ""), locale)


def locale_of(user):
    """The person's language if we offer it, otherwise the organization's. `user` may be anonymous or None."""
    profile = getattr(user, "profile", None) if getattr(user, "is_authenticated", False) else None
    if profile is not None and profile.language in LOCALES:
        return profile.language
    # Imported here: settings modules and error texts are needed before models are loaded.
    from projectzero.core.models import OrgSettings

    # This column alone: a migration may ask before the later columns of the table are there.
    return OrgSettings.objects.values_list("default_locale", flat=True).first() or "en"


def current_locale():
    return locale_of(crum.get_current_user())
