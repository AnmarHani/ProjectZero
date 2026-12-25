# SPDX-License-Identifier: AGPL-3.0-only

"""What the standards fix about connecting a program: addresses, and where everything is found."""

import os
import re
from pathlib import Path

import pytest
from django.test import Client, override_settings

from projectzero.core.errors import Invalid
from projectzero.org.connect import finding, programs

pytestmark = [pytest.mark.unit, pytest.mark.feature("security")]

REPO = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).parents[5])


@pytest.mark.parametrize(
    "address",
    [
        "https://agent.example.net/callback",
        "https://agent.example.net:8443/callback?app=1&b=%20",
        "https://agent.example.net",
        "http://localhost/callback",
        "http://127.0.0.1:51234/",
        "http://[::1]:51234/callback",
    ],
)
def test_a_program_may_return_to_https_or_to_the_own_computer(address):
    assert programs.is_acceptable(address)


@pytest.mark.parametrize(
    "address",
    [
        None,
        "",
        "/callback",
        "//agent.example.net/callback",
        "http://agent.example.net/callback",
        "http://localhost.example.net/callback",
        "http://localhost@agent.example.net/callback",
        "http://127.0.0.1.example.net/",
        "http://127.0.0.2/",
        "https://person@agent.example.net/callback",
        "https://agent.example.net/callback#part",
        "https://agent.example.net\\@elsewhere.example.net/",
        "https://agent.example.net/a\\b",
        "https://agent.example.net/a b",
        "https://agent.example.net/a\n",
        "https://agent.example.net/\u202e",
        "https://аgent.example.net/callback",
        # Without regard to case these are an "i", an "i", an "s" and a "k" to Python, and not to a person.
        "https://\u0131nside.example.net/callback",
        "https://\u0130nside.example.net/callback",
        "https://de\u017fk.example.net/callback",
        "https://des\u212a.example.net/callback",
        "http\u017f://agent.example.net/callback",
        "http://localhost:\u0661/callback",
        "https:///callback",
        "https://agent.example.net:port/",
        "javascript:alert(1)",
        "data:text/html,x",
        "desk://callback",
        "https://agent.example.net/" + "x" * 1000,
    ],
)
def test_a_program_may_return_to_no_other_address(address):
    assert not programs.is_acceptable(address)


@pytest.mark.parametrize("host", ["\u0131nside.example.net", "des\u212a.example.net", "de\u017fk.example.net"])
def test_the_address_of_a_description_has_no_letter_that_passes_for_another(host):
    with pytest.raises(Invalid) as refused:
        programs.find(f"https://{host}/client.json")
    assert refused.value.code == "connect_unknown"


@pytest.mark.parametrize(
    ("asked", "known", "same"),
    [
        ("http://localhost:1/a", "http://localhost/a", True),
        ("http://localhost:1/a", "http://localhost:2/a", True),
        ("http://localhost:1/a", "http://127.0.0.1:1/a", False),
        ("http://localhost:1/a", "http://localhost:1/b", False),
        ("http://localhost:1/a?b", "http://localhost:1/a", False),
        ("https://localhost:1/a", "http://localhost:1/a", False),
        ("https://agent.example.net:1/a", "https://agent.example.net:2/a", False),
        ("https://Agent.example.net/a", "https://agent.example.net/a", False),
    ],
)
def test_addresses_are_the_same_letter_by_letter_but_for_the_port_of_the_own_computer(asked, known, same):
    program = programs.Program("id", "Desk agent", (known,), None)
    assert programs.returns_to(program, asked) is same


@pytest.mark.django_db
def test_the_documents_say_what_the_standards_ask_for():
    with override_settings(APP_BASE_URL="https://work.example.com/"):
        for path in ("", "/api/mcp", "/api/mcp/"):
            answer = Client().get("/.well-known/oauth-protected-resource" + path)
            assert answer.status_code == 200 and answer["Content-Type"] == "application/json"
            said = answer.json()
            assert said["resource"] == "https://work.example.com" + (path or "/api/mcp")
            assert said["authorization_servers"] == ["https://work.example.com"]
            assert said["bearer_methods_supported"] == ["header"]
        server = Client().get("/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == "https://work.example.com"
    assert server["authorization_endpoint"] == "https://work.example.com/connect"
    for name, end in (("token", "token"), ("registration", "register"), ("revocation", "revoke")):
        assert server[f"{name}_endpoint"] == f"https://work.example.com/api/pz/connect/{end}/"
    assert server["response_types_supported"] == ["code"]
    assert server["grant_types_supported"] == ["authorization_code", "refresh_token"]
    assert server["code_challenge_methods_supported"] == ["S256"]
    assert server["token_endpoint_auth_methods_supported"] == ["none"]
    assert server["client_id_metadata_document_supported"] is True
    assert server["authorization_response_iss_parameter_supported"] is True


@pytest.mark.parametrize(
    ("resource", "is_ours"),
    [
        ("https://work.example.com/api/mcp", True),
        ("https://work.example.com/api/mcp/", True),
        ("HTTPS://Work.Example.com/api/mcp", True),
        ("https://work.example.com", False),
        ("https://work.example.com/api/v1/", False),
        ("https://work.example.com/api/mcp?x=1", False),
        ("https://work.example.com/api/mcp#x", False),
        ("http://work.example.com/api/mcp", False),
        ("https://[", False),
        ("", False),
    ],
)
def test_a_token_is_asked_for_this_server_and_its_address_for_agents(resource, is_ours):
    with override_settings(APP_BASE_URL="https://work.example.com"):
        assert finding.is_ours(resource) is is_ours


@pytest.mark.parametrize("name", ["Caddyfile.ce", "Caddyfile.aio.ce", "Caddyfile.projectzero"])
def test_every_proxy_sends_the_documents_to_the_api(name):
    text = (REPO / "apps/proxy" / name).read_text()
    assert "/.well-known/oauth-*" in text


@pytest.mark.parametrize("name", ["Caddyfile.ce", "Caddyfile.aio.ce", "Caddyfile.projectzero"])
def test_no_page_can_be_shown_inside_another_one(name):
    text = (REPO / "apps/proxy" / name).read_text()
    # For every address, so without a path before the name of the header.
    [policy] = re.findall(r'^\s*header Content-Security-Policy "([^"]+)"', text, re.M)
    assert "frame-ancestors 'none'" in policy
