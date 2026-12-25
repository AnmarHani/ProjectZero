# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Steps that call any web service, and those that write in a channel."""

from urllib.parse import urlencode, urlsplit, urlunsplit

from projectzero.auto.flow import check, connections, outside, steps
from projectzero.auto.flow.steps import ERROR, NEXT, OUTSIDE, Done, Field
from projectzero.auto.registry import Bad

WITH_BODY = ["POST", "PUT", "PATCH", "DELETE"]
NAME = Field("name", "text", required=True, most=100)
VALUE = Field("value", "text", templated=True, most=4000)


def _check(place, user_id, params):
    for i, row in enumerate(params["headers"] or []):
        if not connections.is_free(row["name"]):
            raise Bad("bad_header", f"headers.{i}.name")
    if params["connection"] and "{{" not in params["url"]:
        row = connections.ready(user_id, params["connection"], "http")
        if outside.address_of(params["url"])[1] not in row.hosts:
            raise Bad("wrong_host", "url")


@steps.register(
    "http",
    "web",
    icon="globe",
    effect=OUTSIDE,
    available=outside.not_allowed,
    check=_check,
    ports=(NEXT, ERROR),
    ports_from="branches",
    fields=(
        Field("method", "choice", required=True, default="GET", options=("GET", *WITH_BODY)),
        Field("url", "url", required=True, templated=True),
        Field("connection", "connection", source="http"),
        Field("query", "rows", templated=True, item_fields=(NAME, VALUE)),
        Field("headers", "rows", templated=True, item_fields=(NAME, VALUE)),
        Field(
            "body",
            "choice",
            default="none",
            options=("none", "json", "form", "text"),
            shown_if={"method": WITH_BODY},
        ),
        Field("json", "json", required=True, templated=True, shown_if={"method": WITH_BODY, "body": "json"}),
        Field(
            "form", "rows", templated=True, item_fields=(NAME, VALUE), shown_if={"method": WITH_BODY, "body": "form"}
        ),
        Field("text", "long_text", templated=True, shown_if={"method": WITH_BODY, "body": "text"}),
        Field("timeout", "number", required=True, default=30, least=1, most=30),
        Field("branches", "codes"),
        # Only in flows from before there were branches: every answer goes on, whatever its status.
        Field("any_status", "switch", default=False, shown_if={"any_status": True}),
    ),
    sample={"status": 200, "headers": {"content-type": "application/json"}, "body": {"id": 1}},
)
def http(ctx, params):
    _check(ctx.place, ctx.author.id, params)
    row = params["connection"] and connections.ready(ctx.author.id, params["connection"], "http")
    secret = connections.secret_of(row) if row else None
    headers, data = _body(params)
    headers |= {each["name"].lower(): each["value"] for each in params["headers"] or []}
    parts = urlsplit(params["url"])
    query = "&".join(filter(None, (parts.query, urlencode(_pairs(params["query"])))))
    address = urlunsplit(parts._replace(query=query))
    answer = outside.call(
        params["method"], address, headers=headers, data=data, secret=secret, seconds=params["timeout"], stay=False
    )
    told = {"status": answer.status, "headers": answer.headers, "body": _content(answer)}
    told = secret.hide(told) if secret else told
    for branch in params["branches"] or []:
        if any(_fits(answer.status, code) for code in check.codes_in(branch["is"])):
            return Done(told, branch["key"])
    if params.get("any_status") or _fits(answer.status, "2**"):
        return told
    outside.refuse(answer, secret, told)


def _fits(status, code):
    return all(wanted in ("*", digit) for wanted, digit in zip(code, str(status), strict=True))


def _pairs(rows):
    return [(row["name"], row["value"]) for row in rows or []]


def _body(params):
    match params.get("body"):
        case "json":
            return outside.as_json(params["json"])
        case "form":
            return {"content-type": "application/x-www-form-urlencoded"}, urlencode(_pairs(params["form"])).encode()
        case "text":
            return {"content-type": "text/plain; charset=utf-8"}, params["text"].encode()
    return {}, None


def _content(answer):
    """What it says as data where it is JSON, and otherwise as text. Pictures and other files are left out."""
    if "json" in answer.headers.get("content-type", "") and (found := answer.data) is not None:
        return found
    return None if b"\0" in answer.content else answer.text


def _tell(ctx, params, source, content):
    row = connections.ready(ctx.author.id, params["connection"], source)
    outside.check(*connections.post(row, content))
    return {"sent": True}


def _message(kind, source, icon):
    return steps.register(
        kind,
        "apps",
        icon=icon,
        effect=OUTSIDE,
        available=outside.not_allowed,
        fields=(
            Field("connection", "connection", required=True, source=source),
            Field("text", "long_text", required=True, templated=True, most=4000),
        ),
        sample={"sent": True},
    )


@_message("slack_message", "slack", "slack")
def slack(ctx, params):
    text = params["text"]
    # Three characters would be read as a mention or a link, and could call a whole channel.
    for sign, name in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;")):
        text = text.replace(sign, name)
    return _tell(ctx, params, "slack", {"text": text})


@_message("teams_message", "teams", "message-square-text")
def teams(ctx, params):
    lines = [{"type": "TextBlock", "text": line, "wrap": True} for line in params["text"].splitlines() if line.strip()]
    card = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": lines,
    }
    attachment = {"contentType": "application/vnd.microsoft.card.adaptive", "contentUrl": None, "content": card}
    return _tell(ctx, params, "teams", {"type": "message", "attachments": [attachment]})
