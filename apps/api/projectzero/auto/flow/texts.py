# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What is said about a problem of a draft and about an error of a run: the same words for the same thing."""

from projectzero.auto.registry import Bad
from projectzero.core import i18n
from projectzero.core.errors import PzError


def _known(code, locale):
    texts, older = i18n.catalogue(locale, "flows"), i18n.catalogue(locale, "automation")
    return texts.get(f"problem.{code}") or older.get(f"error.{code}")


def is_known(code):
    return _known(code, "en") is not None


def problem(code, locale):
    return _known(code, locale) or i18n.t("flows.problem.run_failed", locale)


def told(error, user):
    """`(code, text)` to keep of an exception. The text is for the author alone, and only where the code has none."""
    if isinstance(error, Bad):
        return error.code[:64], getattr(error, "text", "")[:1000]
    if isinstance(error, PzError):
        locale = i18n.locale_of(user)
        text = "" if _known(error.code, locale) else i18n.t(error.message_key, locale, **error.details)
        return error.code[:64], text[:1000]
    # Its text could tell what the author may not know.
    return "run_failed", ""


def error(code, text, locale):
    if not code:
        return None
    return {"code": code, "message": " ".join(filter(None, (_known(code, locale), text))) or problem(code, locale)}
