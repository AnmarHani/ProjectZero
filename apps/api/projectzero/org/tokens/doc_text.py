# SPDX-License-Identifier: AGPL-3.0-only

"""The text and the name of a doc, written by a program.

The editor works with a form of its own, `description_binary`, which holds the name too, and a program sends only
HTML. So that form is emptied, and the live server makes it anew from the HTML and the name when somebody opens the
doc. It keeps an open doc in its memory and would write over whatever changed meanwhile, so nobody may have it open.
The live server asks about each open doc when it is opened and every minute after that, and `opened` remembers it a
little longer.
"""

from django.core.cache import cache
from django.db import transaction

from projectzero.core import by_token, hooks
from projectzero.core.errors import Conflict, Invalid, error_response

REMEMBERED = 90  # seconds


def _key(page_id):
    return f"pz:doc_open:{page_id}"


def opened(page_id):
    cache.set(_key(page_id), True, timeout=REMEMBERED)


def _refused(request):
    return error_response(Conflict("doc_is_open", {"seconds": REMEMBERED}, message_key="docs.is_open"), request)


def _only_html(request):
    for name in ("description_binary", "description_json"):
        request.data.pop(name, None)


def made(request):
    if by_token.came_with_one(request):
        _only_html(request)


def named(request, page):
    """Like `written`, for a new name."""
    if not by_token.came_with_one(request) or request.data["name"] == page.name:
        return None
    if cache.get(_key(page.id)):
        return _refused(request)
    page.description_binary, page.pz_by_program = None, True
    return None


def written(request, page):
    """Prepares the change, or gives the answer that refuses it. Nothing happens to what the live server sends."""
    if not by_token.came_with_one(request):
        return None
    text = request.data.get("description_html")
    if not isinstance(text, str):
        return error_response(Invalid(details={"fields": {"description_html": ["required"]}}), request)
    if cache.get(_key(page.id)):
        return _refused(request)
    _only_html(request)
    request.data["description_html"] = text or "<p></p>"
    page.description_binary, page.description_json, page.pz_by_program = None, {}, True
    return None


def saved(request, page):
    """Whoever opened the doc since then may have what was there before, so the change is taken back. Call it inside
    `transaction.atomic()`."""
    if not getattr(page, "pz_by_program", False) or not cache.get(_key(page.id)):
        return None
    transaction.set_rollback(True)
    return _refused(request)


hooks.register("doc_opened", opened)
hooks.register("doc_made_by_program", made)
hooks.register("doc_name_from_program", named)
hooks.register("doc_text_from_program", written)
hooks.register("doc_saved_by_program", saved)
