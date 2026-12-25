# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811

"""The Model Context Protocol at /api/mcp: what stands around the tools."""

import base64
import json

import pytest

from projectzero.mcp import protocol
from projectzero.mcp.protocol import META, NEWEST, WITH_HANDSHAKE
from projectzero.mcp.server import INSTRUCTIONS
from projectzero.tests.agent import ADDRESS, Agent, agent
from projectzero.tests.office import office  # noqa: F401
from projectzero.tests.tokens import program

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CALL = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}


@pytest.fixture
def sara(office):
    return agent(office.sara)


def error_of(answer):
    return answer.status_code, answer.json()["error"]["code"]


def test_a_client_learns_what_the_server_speaks(sara):
    answer = sara.ask("server/discover")
    assert (answer.status_code, answer.headers["Content-Type"]) == (200, "application/json")
    said = answer.json()
    assert (said["jsonrpc"], said["id"]) == ("2.0", 7)
    result = said["result"]
    assert result["resultType"] == "complete"
    assert result["supportedVersions"] == [NEWEST, *WITH_HANDSHAKE]
    assert result["capabilities"] == {"tools": {}}
    assert result["instructions"] == INSTRUCTIONS
    assert (result["ttlMs"], result["cacheScope"]) == (0, "private")
    assert result["_meta"][f"{META}serverInfo"]["name"] == "projectzero"


def test_nothing_is_kept_between_two_messages(sara):
    for method in ("server/discover", "tools/list"):
        answer = sara.ask(method)
        assert answer.headers["Cache-Control"] == "no-store"
        assert not answer.cookies
        assert "Mcp-Session-Id" not in answer.headers


@pytest.mark.parametrize("version", WITH_HANDSHAKE)
def test_a_client_that_shakes_hands_first_works_too(sara, version):
    about = {"protocolVersion": version, "capabilities": {}, "clientInfo": {"name": "tests", "version": "1"}}
    hello = sara.post(CALL | {"method": "initialize", "params": about}, MCP_Protocol_Version=None).json()["result"]
    assert (hello["protocolVersion"], hello["serverInfo"]["name"]) == (version, "projectzero")
    assert (hello["capabilities"], hello["instructions"]) == ({"tools": {}}, INSTRUCTIONS)

    ready = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    assert sara.post(ready, MCP_Protocol_Version=version).status_code == 202
    assert sara.post(CALL | {"method": "ping"}, MCP_Protocol_Version=version).json()["result"] == {}
    listed = sara.post(CALL, MCP_Protocol_Version=version).json()["result"]
    assert listed.keys() == {"tools"} and len(listed["tools"]) == 8
    call = CALL | {"method": "tools/call", "params": {"name": "read", "arguments": {"ref": "me"}}}
    assert sara.post(call, MCP_Protocol_Version=version).json()["result"]["isError"] is False


def test_an_unknown_version_in_the_handshake_gets_the_newest_that_has_one(sara):
    hello = sara.post(CALL | {"method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
    assert hello.json()["result"]["protocolVersion"] == WITH_HANDSHAKE[0]


def test_a_notification_gets_no_body(sara):
    answer = sara.post({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 1}})
    assert (answer.status_code, answer.content) == (202, b"")


@pytest.mark.parametrize(
    "body, code",
    [
        ("{", protocol.PARSE_ERROR),
        ('{"jsonrpc": "2.0", "id": 1, "method": "ping", "params": {"a": NaN}}', protocol.PARSE_ERROR),
        ("[" * 100_000, protocol.PARSE_ERROR),
        (b"\xff\xfe\x00", protocol.PARSE_ERROR),
        ("[]", protocol.INVALID_REQUEST),
        (json.dumps([CALL, CALL]), protocol.INVALID_REQUEST),
        (json.dumps({"id": 1, "method": "tools/list"}), protocol.INVALID_REQUEST),
        (json.dumps(CALL | {"id": None}), protocol.INVALID_REQUEST),
        (json.dumps(CALL | {"id": True}), protocol.INVALID_REQUEST),
        (json.dumps({"jsonrpc": "2.0", "id": 1, "result": {}}), protocol.INVALID_REQUEST),
        (json.dumps(CALL | {"params": []}), protocol.INVALID_PARAMS),
        (json.dumps(CALL), protocol.INVALID_PARAMS),
    ],
)
def test_what_is_no_message_is_refused(sara, body, code):
    assert error_of(sara.post(body)) == (400, code)


def test_the_headers_must_say_what_the_body_says(sara):
    def refused(**headers):
        return error_of(sara.ask("tools/call", {"name": "read", "arguments": {"ref": "me"}}, **headers))

    mismatch = (400, protocol.HEADER_MISMATCH)
    assert refused(MCP_Protocol_Version=None) == mismatch
    assert refused(MCP_Protocol_Version=WITH_HANDSHAKE[0]) == mismatch
    assert refused(Mcp_Method="tools/list") == refused(**{"Mcp-Method": "tools/list"}) == mismatch
    assert refused(**{"Mcp-Method": None}) == mismatch
    assert refused(**{"Mcp-Name": None}) == refused(**{"Mcp-Name": "find"}) == mismatch
    assert refused(**{"Mcp-Name": "=?base64?%%%?="}) == mismatch
    coded = f"=?base64?{base64.b64encode(b'read').decode()}?="
    answer = sara.ask("tools/call", {"name": "read", "arguments": {"ref": "me"}}, **{"Mcp-Name": coded})
    assert answer.status_code == 200


def test_a_version_that_nobody_speaks_is_named(sara):
    answer = sara.ask("tools/list", MCP_Protocol_Version="2030-01-01")
    assert error_of(answer) == (400, protocol.UNSUPPORTED_VERSION)
    data = answer.json()["error"]["data"]
    assert data == {"supported": [NEWEST, *WITH_HANDSHAKE], "requested": "2030-01-01"}


def test_what_the_server_does_not_have(sara):
    for method in ("resources/list", "subscriptions/listen", "initialize", "ping", "nothing"):
        assert error_of(sara.ask(method)) == (404, protocol.METHOD_NOT_FOUND)
    older = sara.post(CALL | {"method": "resources/list"}, MCP_Protocol_Version=WITH_HANDSHAKE[0])
    assert error_of(older) == (200, protocol.METHOD_NOT_FOUND)
    unknown = sara.ask("tools/call", {"name": "delete_everything", "arguments": {}})
    assert error_of(unknown) == (200, protocol.INVALID_PARAMS)
    assert error_of(sara.ask("tools/list", {"cursor": "2"})) == (200, protocol.INVALID_PARAMS)


def test_only_post(sara):
    headers = {"Authorization": f"Bearer {sara.secret}"}
    for method in ("GET", "DELETE", "PUT"):
        answer = sara.client.generic(method, ADDRESS, headers=headers)
        assert (answer.status_code, answer.headers["Allow"]) == (405, "POST")


def test_with_and_without_a_slash_at_the_end(sara):
    message = CALL | {"params": {}}
    answers = [sara.post(message, path, MCP_Protocol_Version=WITH_HANDSHAKE[0]) for path in (ADDRESS, f"{ADDRESS}/")]
    assert [answer.status_code for answer in answers] == [200, 200]
    assert answers[0].json() == answers[1].json()


def test_a_message_has_a_limit(sara):
    answer = sara.post(json.dumps(CALL | {"params": {"text": "a" * 1024 * 1024}}))
    assert (answer.status_code, answer.json()["code"]) == (413, "message_too_large")


def test_a_page_of_another_site_is_refused_even_with_a_token(sara, settings):
    settings.CORS_ALLOWED_ORIGINS = ["https://work.example.com"]
    for origin in ("https://other.example.com", "null", "", "https://work.example.com.other.example.com"):
        answer = sara.ask("tools/list", Origin=origin)
        assert (answer.status_code, answer.json()["code"]) == (403, "origin_not_allowed"), origin
    assert sara.ask("tools/list", Origin="https://work.example.com").status_code == 200
    # Nor does it learn whether a token is a good one.
    settings.CORS_ALLOWED_ORIGINS = []
    for secret in (sara.secret, "pz_nothing"):
        assert Agent(secret).ask("tools/list", Origin="https://other.example.com").status_code == 403


def test_a_token_is_needed_and_a_session_is_not_enough(office, sara):
    for secret in ("", "pz_nothing", "something"):
        answer = Agent(secret).ask("tools/list")
        assert (answer.status_code, answer.json()["code"]) == (401, "token_not_accepted")
        assert answer.headers["WWW-Authenticate"].startswith("Bearer")
    sara.client.force_login(office.sara)
    assert sara.ask("tools/list", Authorization=None).status_code == 401


def test_it_is_no_address_for_programs(office):
    """A tool cannot call the tools."""
    assert program(office.sara)("POST", "mcp/", CALL).status_code == 404


def test_every_call_inside_counts(office, settings):
    settings.CACHES, settings.PZ_TOKEN_CALLS_PER_MINUTE = LOCMEM, 6
    call = agent(office.sara)
    assert call("read", ref="me")["you_are"]
    refused = call.refused("read", ref="WEB", kind="project")
    assert "too many calls" in refused["error"] and refused["next"].startswith("Wait ")
    answer = call.ask("tools/list")
    assert (answer.status_code, answer.json()["code"]) == (429, "too_many_calls")
    assert answer.headers["Retry-After"]
