# SPDX-License-Identifier: AGPL-3.0-only

"""How the addresses for programs look from outside, whatever the view inside does: one way to page, one form of a
refusal, and no fields that mean nothing here.

A list is always `{"results": […], "next_cursor": …, "total_count": …}` and takes `limit` and `cursor`. Some views page
by themselves, by a cursor or by the number of the page, and others answer with everything, which is cut here, but only
for `GET`: the next page of a change would be the change once more. A cursor that is made here begins with `_NUMBERED`
or with `_OWN`. Where it counts pages, it also says how many rows each of them has.

`asked`, `shown` and `refused` do the work without a request, for whoever calls a view from inside for a token.
"""

import json
import re
from collections import defaultdict
from typing import NamedTuple

from django.core.serializers.json import DjangoJSONEncoder

from projectzero.core import by_token, i18n
from projectzero.core.errors import Invalid, NotFound, PzError, error_response
from projectzero.org.tokens import addresses
from projectzero.org.tokens.v1 import MCP

USUAL, MOST = 50, 100
_OWN, _NUMBERED = "o", "p"

# Left over from the tables, said elsewhere in the same answer, or only about the pages of the app, so it is left out of
# every answer.
HIDDEN = frozenset(
    (
        *("workspace", "workspace_id", "workspace_detail", "workspace_slug", "workspace__slug", "last_workspace_id"),
        *("deleted_at", "is_deleted", "is_draft", "draft_issue", "storage_metadata", "view_props", "icon_prop"),
        *("description_binary", "description_json", "description_stripped", "description_text"),
        *("comment_json", "comment_stripped", "is_issue_type_enabled"),
        *("onboarding_step", "mobile_onboarding_step", "product_tour", "goals", "use_case", "is_tour_completed"),
        *("is_onboarded", "is_mobile_onboarded", "is_navigation_tour_completed", "is_subscribed_to_changelog"),
        *("billing_address", "billing_address_country", "has_billing_address", "has_marketing_email_consent"),
        *("bot_type", "masked_at", "is_managed", "is_staff", "is_superuser", "is_email_valid", "created_location"),
        *("is_password_expired", "is_password_reset_required", "last_location", "last_login_ip", "last_login_uagent"),
        *("last_logout_ip", "last_logout_time", "token_updated_at"),
    )
)
# Their keys were chosen by people or belong to a kind, so nothing is left out below them.
FREE = frozenset(
    (
        *("filters", "rich_filters", "display_filters", "display_properties", "conditions", "only_when", "spec"),
        *("draft", "payload", "params", "sample", "input", "inputs", "output", "values", "before", "after", "config"),
        *("fields", "attributes", "metadata", "logo_props", "theme", "look", "schema"),
    )
)
# What the paging of a view inside says besides the rows.
_PAGING = {
    "grouped_by",
    "sub_grouped_by",
    "next_cursor",
    "prev_cursor",
    "next_page_results",
    "prev_page_results",
    "count",
    "total_pages",
    "total_results",
    "total_count",
    "extra_stats",
}
# An address inside, which a token does not open.
_LINK = re.compile(r"(/api/(?!v1/)[^?#\s]+)(\S*)")
# A list of work items in groups has another form, so a program puts them together by itself.
_GROUPS = ("group_by", "sub_group_by")
# These begin with 1000 rows and stumble over a cursor that is none.
_PLAIN = re.compile(r"/description-versions/?$")
# How many rows a page has, and how many pages were before.
_PLAIN_CURSOR = re.compile(r"(\d{1,3}):(\d{1,9}):[01]")
# The number of the page, and how many rows each has.
_NUMBERED_CURSOR = re.compile(rf"{_NUMBERED}(\d{{1,9}}):(\d{{1,3}})")
_OWN_CURSOR = re.compile(rf"{_OWN}(\d{{1,9}})")
# The views inside read such a cursor as numbers, and too long a one is an error of the server there.
_NUMBERS = re.compile(r"[\d:.]+")
_LONGEST_NUMBER, _LONGEST_CURSOR = 9, 200
# What only a view inside takes. From outside it is `limit`.
INSIDE = frozenset({"limit", "cursor", "per_page", *_GROUPS})

_CODES = {
    400: "invalid",
    401: "token_not_accepted",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "too_large",
    429: "too_many_calls",
}
# What some views inside say instead of a sentence.
_SHOUTED = {
    "PAGE_LOCKED": "doc_is_locked",
    "PAGE_ARCHIVED": "doc_is_archived",
    "INVALID_ARCHIVE_STATE_GROUP": "only_finished_go_to_the_archive",
}
_WORDS = [
    (re.compile(r"\bissue", re.I), "work item"),
    (re.compile(r"\bpage\b", re.I), "doc"),
    (re.compile(r"\bworkspace", re.I), "organization"),
]


class Asked(NamedTuple):
    limit: int
    # How many rows of a view that does not page were on the pages before. None when the view pages by itself.
    start: int | None


def asked(query, path=""):
    """What the program asked for, and `query`, a mutable `QueryDict`, as the view inside `path` takes it."""
    limit, cursor = _number(query.get("limit") or str(USUAL)), query.get("cursor") or ""
    if limit is None or not 0 < limit <= MOST:
        raise Invalid(details={"fields": {"limit": [f"1 to {MOST}"]}})
    own, numbered, plain = (one.fullmatch(cursor) for one in (_OWN_CURSOR, _NUMBERED_CURSOR, _PLAIN_CURSOR))
    if numbered or plain:
        # With pages of another size, rows would be left out or come twice.
        limit = int(numbered[2] if numbered else plain[1])
    is_wrong = not (own or numbered or plain) and (
        cursor[:1] in (_OWN, _NUMBERED)
        or len(cursor) > _LONGEST_CURSOR
        or _NUMBERS.fullmatch(cursor)
        and _number(cursor) is None
        or cursor
        and _PLAIN.search(path)
    )
    if is_wrong or not 0 < limit <= MOST:
        raise Invalid(details={"fields": {"cursor": ["invalid"]}})
    # Of a chart the groups are part of the question.
    groups = () if "analytics" in path else _GROUPS
    for name in ("limit", "per_page", *groups, *(["cursor"] if own or numbered or not cursor else [])):
        query.pop(name, None)
    if own:
        return Asked(limit, int(own[1]))
    if _PLAIN.search(path):
        query["cursor"] = cursor or f"{limit}:0:0"
    query["per_page"] = str(limit)
    if numbered:
        query["page"] = numbered[1]
    return Asked(limit, None)


def _number(text):
    return int(text) if text.isdecimal() and len(text) <= _LONGEST_NUMBER else None


def closer(cursor, most):
    """`(cursor, limit)` that begin at the same row and give `most` rows or a few less. For who gets more than fits.

    Some cursors count pages, so there the new limit has to go into the rows before without a rest."""
    if plain := _PLAIN_CURSOR.fullmatch(cursor):
        limit, pages = int(plain[1]), int(plain[2])
    elif numbered := _NUMBERED_CURSOR.fullmatch(cursor):
        limit, pages = int(numbered[2]), int(numbered[1]) - 1
    else:
        return cursor, most
    before = pages * limit
    size = next(size for size in range(most, 0, -1) if before % size == 0)
    after = before // size
    return (f"{size}:{after}:0" if plain else f"{_NUMBERED}{after + 1}:{size}"), size


def shown(data, question, *, pages=True):
    """The answer of a view as a program gets it. Without `pages` a list that the view does not page stays whole."""
    data = _for_programs(data)
    if isinstance(data, list):
        data = {"results": data}
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        return data
    if "next_page_results" in data:
        rest = {key: value for key, value in data.items() if key not in _PAGING}
        cursor = data["next_cursor"] if data["next_page_results"] else None
        return {**rest, "next_cursor": cursor, "total_count": data.get("total_count", data.get("total_results"))}
    if "next_page" in data:
        rest = {key: value for key, value in data.items() if key not in ("next_page", "total")}
        cursor = data["next_page"] and f"{_NUMBERED}{data['next_page']}:{question.limit}"
        return {**rest, "next_cursor": cursor, "total_count": data.get("total")}
    if "next_cursor" in data:
        return {**data, "total_count": data.get("count")}
    rows, start, end = data["results"], 0, len(data["results"])
    if pages:
        start = question.start or 0
        end = start + question.limit
    return {
        **data,
        "results": rows[start:end],
        "next_cursor": f"{_OWN}{end}" if end < len(rows) else None,
        "total_count": len(rows),
    }


def hidden_among(names):
    """What Plane keeps beside `token_updated_at` in an account opens nothing, but looks as if it did."""
    return HIDDEN | {"token"} if "token_updated_at" in names else HIDDEN


def _for_programs(value, *, free=False):
    if isinstance(value, list):
        return [_for_programs(one, free=free) for one in value]
    if isinstance(value, dict):
        left_out = () if free else hidden_among(value)
        return {
            key: _for_programs(one, free=free or key in FREE and isinstance(one, dict))
            for key, one in value.items()
            if key not in left_out
        }
    if isinstance(value, str) and (link := _LINK.fullmatch(value)):
        return addresses.outside(link[1]) + link[2]
    return value


def refused(status, data, locale):
    """`{"code", "message", "details"}` of a refusal that a view inside worded in its own way."""
    if isinstance(data, dict) and {"code", "message", "details"} <= data.keys():
        return data
    if isinstance(data, dict) and (code := _SHOUTED.get(data.get("error_message"))):
        return {"code": code, "message": i18n.t(f"api.error.{code}", locale), "details": {}}
    code = "server_error" if status >= 500 else _CODES.get(status, "invalid")
    said, details = _said(data) if isinstance(data, (dict, list)) and status < 500 else (None, {})
    return {"code": code, "message": said or i18n.t(f"api.error.{code}", locale), "details": details}


def _said(data):
    """The sentence in the answer, and the rest of it."""
    for key in ("error", "detail", "message"):
        if isinstance(data, dict) and isinstance(data.get(key), str):
            return _in_our_words(data[key]), {name: value for name, value in data.items() if name != key}
    said, codes = [], defaultdict(list)
    for path, one in _errors(data):
        if isinstance(one, str):
            said.append(f"{path}: {_in_our_words(one)}" if path else _in_our_words(one))
        if path:
            codes[path].append(getattr(one, "code", "invalid"))
    return " ".join(said), {"fields": codes} if codes else {}


def _errors(data, path=""):
    """`(path, error)` for each, however deep: the second of `members` without a role is at `members.1.role`."""
    if isinstance(data, dict):
        for name, one in data.items():
            yield from _errors(one, f"{path}.{name}" if path else str(name))
    elif isinstance(data, list):
        for index, one in enumerate(data):
            inside = isinstance(one, (dict, list))
            yield from _errors(one, f"{path}.{index}".lstrip(".") if inside else path)
    else:
        yield path, data


def _in_our_words(text):
    for pattern, word in _WORDS:
        text = pattern.sub(lambda found, word=word: word.capitalize() if found[0][0].isupper() else word, text)
    return text


class PublicFormMiddleware:
    """Comes after the one that packs the answers, so that it reads them as they are."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # What agents get has the form of their protocol.
        if not by_token.came_with_one(request) or request.path_info == f"/{MCP}":
            return self.get_response(request)
        query = request.GET.copy()
        try:
            question = asked(query, request.path_info)
        except PzError as error:
            return error_response(error, request)
        request.GET = query
        request.META["QUERY_STRING"] = query.urlencode()
        # Some views of Plane pack their answer themselves, and then it could not be read here.
        packing = request.META.pop("HTTP_ACCEPT_ENCODING", None)
        try:
            response = self.get_response(request)
        finally:
            if packing is not None:
                request.META["HTTP_ACCEPT_ENCODING"] = packing
        if response.status_code < 300:
            pages = request.method in ("GET", "HEAD")
            return _changed(response, lambda data: shown(data, question, pages=pages))
        if response.status_code == 404:
            return error_response(NotFound(), request)
        if response.status_code >= 400:
            return _refused(request, response)
        return response


def _changed(response, change):
    is_json = response.get("Content-Type", "").split(";")[0] == "application/json"
    if is_json and not response.streaming and response.content:
        _write(response, change(json.loads(response.content)))
    return response


def _refused(request, response):
    data = getattr(response, "data", None)  # The codes of the fields stand only there.
    if data is None and not response.streaming and "json" in response.get("Content-Type", ""):
        data = json.loads(response.content or "null")
    _write(response, refused(response.status_code, data, i18n.locale_of(request.user)))
    response["Content-Type"] = "application/json"
    return response


def _write(response, data):
    response.content = json.dumps(data, cls=DjangoJSONEncoder, ensure_ascii=False, separators=(",", ":"))
    if "Content-Length" in response:
        response["Content-Length"] = str(len(response.content))
