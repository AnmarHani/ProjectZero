# SPDX-License-Identifier: AGPL-3.0-only

"""A small client of the Model Context Protocol, for one agent with an access token."""

import json

from django.test import Client

from projectzero.mcp.protocol import META, NEWEST
from projectzero.tests.tokens import token

ADDRESS = "/api/mcp"


class Agent:
    def __init__(self, secret, client=None):
        self.secret, self.client = secret, client or Client()

    def post(self, message, path=ADDRESS, **headers):
        """The bare answer to a message. A header given as None is left out."""
        given = {
            "Authorization": f"Bearer {self.secret}",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": NEWEST,
            **{name.replace("_", "-"): value for name, value in headers.items()},
        }
        body = message if isinstance(message, str | bytes) else json.dumps(message)
        kept = {name: value for name, value in given.items() if value is not None}
        return self.client.post(path, body, content_type="application/json", headers=kept)

    def ask(self, method, params=None, **headers):
        """The answer to a request of the newest revision."""
        meta = {
            f"{META}protocolVersion": NEWEST,
            f"{META}clientInfo": {"name": "tests", "version": "1"},
            f"{META}clientCapabilities": {},
        }
        named = {"Mcp-Name": params["name"]} if method == "tools/call" else {}
        message = {"jsonrpc": "2.0", "id": 7, "method": method, "params": {**(params or {}), "_meta": meta}}
        return self.post(message, **{"Mcp-Method": method, **named, **headers})

    def tools(self):
        """{name: tool}"""
        return {tool["name"]: tool for tool in self.ask("tools/list").json()["result"]["tools"]}

    def text(self, name, arguments):
        """`(the text of the answer, whether it is an error)`"""
        answer = self.ask("tools/call", {"name": name, "arguments": arguments})
        assert answer.status_code == 200, answer.content
        result = answer.json()["result"]
        [block] = result["content"]
        assert block["type"] == "text"
        return block["text"], result["isError"]

    def __call__(self, name, **arguments):
        """What a tool answers when it works. A `_` at the end of a name is for the words of Python: `in_`."""
        text, is_error = self.text(name, _named(arguments))
        assert not is_error, text
        return json.loads(text)

    def refused(self, name, **arguments):
        text, is_error = self.text(name, _named(arguments))
        assert is_error, text
        return json.loads(text)


def _named(arguments):
    return {name.removesuffix("_"): value for name, value in arguments.items()}


def agent(user, areas=None, places=None):
    return Agent(token(user, areas, places)[1])
