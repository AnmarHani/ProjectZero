# SPDX-License-Identifier: AGPL-3.0-only

import socket
import threading
import time

import pytest
import uvicorn

from projectzero.tests.fake_ai.server import FakeAi


@pytest.fixture(scope="session")
def _fake_ai_server():
    app = FakeAi()
    listener = socket.create_server(("0.0.0.0", 0))
    # Not 127.0.0.1: our own server's address is refused.
    app.url = f"http://{socket.gethostbyname(socket.gethostname())}:{listener.getsockname()[1]}"
    server = uvicorn.Server(uvicorn.Config(app, log_level="critical", lifespan="off"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    yield app
    server.should_exit = True
    thread.join(5)


@pytest.fixture
def fake_ai(_fake_ai_server):
    """A running AI server. `fake_ai.url` is its address, and `fake_ai.requests` is what it was sent."""
    for seen in (_fake_ai_server.requests, _fake_ai_server.headers, _fake_ai_server.left):
        seen.clear()
    _fake_ai_server.offers, _fake_ai_server.key = ["plain", "proposals", "refuse", "silent", "slow"], None
    _fake_ai_server.props, _fake_ai_server.refuses = None, set()
    _fake_ai_server.says, _fake_ai_server.go_on = None, False
    return _fake_ai_server
