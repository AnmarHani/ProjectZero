# SPDX-License-Identifier: AGPL-3.0-only

"""The Model Context Protocol over HTTP: one message in each POST, one JSON object as its answer, and nothing kept
between two of them.

This is the revision 2026-07-28, in which every request says its version and what the client can do. Clients of the two
revisions before it start with `initialize`. They get the same answers and no session, which was never a duty.
"""

import base64
import binascii
import json
import logging
from projectzero.core.middleware import too_deep

logger = logging.getLogger("projectzero.mcp")

NEWEST = "2026-07-28"
WITH_HANDSHAKE = ("2025-11-25", "2025-06-18")
SUPPORTED = (NEWEST, *WITH_HANDSHAKE)
META = "io.modelcontextprotocol/"

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602
INTERNAL_ERROR = -32603
HEADER_MISMATCH, UNSUPPORTED_VERSION = -32020, -32022


class Wrong(Exception):
    """A message that cannot be answered. What a tool refuses is no error of the protocol but its result."""

    def __init__(self, code, message, status=400, data=None):
        super().__init__(message)
        self.status = status
        self.error = {"code": code, "message": message} | ({} if data is None else {"data": data})


def handle(body, headers, server):
    """`(status, message)`, without a message for a notification.

    `server` has `info`, `instructions`, `tools()` and `call(name, arguments)`, which gives the result or None for a
    tool that does not exist.
    """
    named = {}
    try:
        message = _read(body)
        method, params = message["method"], message.get("params", {})
        if "id" not in message:
            return 202, None
        if not isinstance(message["id"], str | int) or isinstance(message["id"], bool):
            raise Wrong(INVALID_REQUEST, "The id must be a string or an integer.")
        named = {"id": message["id"]}
        if not isinstance(params, dict):
            raise Wrong(INVALID_PARAMS, "params must be an object.")
        is_newest = _version(method, params, headers) == NEWEST
        result = _result(method, params, server, is_newest)
    except Wrong as wrong:
        return wrong.status, {"jsonrpc": "2.0", **named, "error": wrong.error}
    except Exception:
        logger.exception("A message of an agent could not be answered")
        error = {"code": INTERNAL_ERROR, "message": "The server failed at this."}
        return 500, {"jsonrpc": "2.0", **named, "error": error}
    if is_newest:
        result = {"resultType": "complete", **result, "_meta": {f"{META}serverInfo": server.info}}
    return 200, {"jsonrpc": "2.0", **named, "result": result}


def _no_constant(name):
    raise ValueError(name)


def _read(body):
    try:
        if too_deep(body if isinstance(body, bytes) else body.encode()):
            raise ValueError("too deep")
        message = json.loads(body, parse_constant=_no_constant)
    except (ValueError, RecursionError):
        raise Wrong(PARSE_ERROR, "The body is not JSON.") from None
    if (
        not isinstance(message, dict)
        or message.get("jsonrpc") != "2.0"
        or not isinstance(message.get("method"), str)
        or {"result", "error"} & message.keys()
    ):
        raise Wrong(INVALID_REQUEST, "The body must be one JSON-RPC 2.0 request or notification.")
    return message


def _version(method, params, headers):
    """The revision that the request follows. What stands in the headers for others on the way must be what the body
    says, because they may have decided by it."""
    meta = params.get("_meta")
    meta = meta if isinstance(meta, dict) else {}
    told, asked = meta.get(f"{META}protocolVersion"), headers.get("MCP-Protocol-Version")
    if method == "initialize" and told is None:
        return WITH_HANDSHAKE[0]
    if asked is None:
        raise Wrong(HEADER_MISMATCH, "Header mismatch: MCP-Protocol-Version is missing.")
    if asked not in SUPPORTED:
        data = {"supported": SUPPORTED, "requested": asked}
        raise Wrong(UNSUPPORTED_VERSION, "Unsupported protocol version", data=data)
    if asked != NEWEST and told is None:
        return asked
    if told is None:
        raise Wrong(INVALID_PARAMS, f"_meta has no {META}protocolVersion.")
    if told != asked:
        raise Wrong(HEADER_MISMATCH, "Header mismatch: MCP-Protocol-Version is not the version in _meta.")
    if asked == NEWEST:
        if not isinstance(meta.get(f"{META}clientCapabilities"), dict):
            raise Wrong(INVALID_PARAMS, f"_meta has no {META}clientCapabilities.")
        _same(headers, "Mcp-Method", method)
        if method == "tools/call":
            _same(headers, "Mcp-Name", params.get("name"))
    return asked


def _same(headers, header, value):
    given = headers.get(header)
    if given is not None and given.startswith("=?base64?") and given.endswith("?="):
        try:
            given = base64.b64decode(given[9:-2], validate=True).decode()
        except (binascii.Error, UnicodeDecodeError):
            given = None
    if given is None or given != value:
        raise Wrong(HEADER_MISMATCH, f"Header mismatch: {header} is missing or not what the body says.")


def _result(method, params, server, is_newest):
    # What a token may do can change at any moment, so nobody keeps the list.
    not_kept = {"ttlMs": 0, "cacheScope": "private"} if is_newest else {}
    offer = {"capabilities": {"tools": {}}, "instructions": server.instructions}
    match method:
        case "server/discover" if is_newest:
            return {"supportedVersions": SUPPORTED, **offer, **not_kept}
        case "initialize" if not is_newest:
            wanted = params.get("protocolVersion")
            version = wanted if wanted in WITH_HANDSHAKE else WITH_HANDSHAKE[0]
            return {"protocolVersion": version, "serverInfo": server.info, **offer}
        case "ping" if not is_newest:
            return {}
        case "tools/list":
            if params.get("cursor") is not None:
                raise Wrong(INVALID_PARAMS, "There is one page of tools, without a cursor.", 200)
            return {"tools": server.tools(), **not_kept}
        case "tools/call":
            name, arguments = params.get("name"), params.get("arguments")
            if not isinstance(name, str) or not isinstance(arguments, dict | None):
                raise Wrong(INVALID_PARAMS, "A call needs a name, and arguments that are an object.")
            result = server.call(name, arguments or {})
            if result is None:
                raise Wrong(INVALID_PARAMS, f"Unknown tool: {name[:128]}", 200)
            return result
    # An older client takes a 404 for a session that is over.
    raise Wrong(METHOD_NOT_FOUND, "Method not found", 404 if is_newest else 200)
