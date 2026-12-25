# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The servers outside, as a test wants them. Nothing ever leaves the machine: names are looked up here, and whatever
is sent ends here. Import the fixture where it is used.

    net.on("api.example.com", {"id": 1})                      # 200 with this JSON, again and again
    net.on("api.example.com", (401, {}, "no"), {"id": 1})     # one after the other
    net.on("api.example.com", lambda call: (200, {}, call.body))
    net.calls[0].host, .method, .path, .query, .headers, .body, .json
"""

import json
import socket
from io import BytesIO
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlsplit

import pytest
import requests
from urllib3 import HTTPResponse

from plane.utils import ip_address


class Net:
    def __init__(self):
        self.calls, self.names, self._says = [], {}, {}

    def on(self, host, *says, ips=None):
        self.names[host.partition(":")[0]] = ips or [f"93.184.216.{len(self.names) + 1}"]
        self._says[host] = list(says)

    def look_up(self, host, *_):
        if host in self.names:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0)) for ip in self.names[host]]
        try:
            socket.inet_aton(host)
        except OSError:
            raise socket.gaierror(host) from None
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (host, 0))]

    def send(self, adapter, request, **options):
        parts = urlsplit(request.url)
        headers = {
            name.lower(): value.decode() if isinstance(value, bytes) else value
            for name, value in request.headers.items()
        }
        host, body = headers.pop("host"), request.body or b""
        body = body if isinstance(body, bytes) else body.encode()
        call = SimpleNamespace(
            host=host,
            ip=parts.hostname,
            scheme=parts.scheme,
            method=request.method,
            path=parts.path,
            query=dict(parse_qsl(parts.query, keep_blank_values=True)),
            headers=headers,
            body=body,
            json=json.loads(body) if "json" in headers.get("content-type", "") else None,
            timeout=options.get("timeout"),
        )
        self.calls.append(call)
        says = self._says[host]
        said = says[0] if len(says) == 1 else says.pop(0)
        if callable(said):
            said = said(call)
        if isinstance(said, Exception):
            raise said
        status, more, content = said if isinstance(said, tuple) else (200, {}, said)
        if not isinstance(content, str | bytes):
            more, content = {"Content-Type": "application/json", **more}, json.dumps(content)
        return self._response(status, more, content, request)

    @staticmethod
    def _response(status, headers, content, request):
        made = requests.Response()
        made.status_code, made.url, made.request = status, request.url, request
        made.headers.update(headers)
        body = BytesIO(content if isinstance(content, bytes) else content.encode())
        made.raw = HTTPResponse(body=body, status=status, headers=headers, preload_content=False)
        return made


@pytest.fixture
def net(monkeypatch):
    made = Net()
    known = SimpleNamespace(getaddrinfo=made.look_up, gaierror=socket.gaierror)
    monkeypatch.setattr(ip_address, "socket", known)
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", lambda *args, **options: made.send(*args, **options))
    return made
