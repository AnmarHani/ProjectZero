# SPDX-License-Identifier: AGPL-3.0-only

"""Answers that arrive while they are being written: `waiting`, `delta`, `item`, `done` and `error` events."""

import asyncio
import json
from contextlib import aclosing

from django.http import StreamingHttpResponse

KEEP_ALIVE_SECONDS = 10


def event(name, data):
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def response(events):
    """Sends what the asynchronous generator `events` yields. It is closed when the person goes away."""
    # The encoding keeps the GZip middleware from collecting small pieces.
    headers = {"Content-Encoding": "identity"}
    return StreamingHttpResponse(_kept_alive(events), content_type="text/event-stream", headers=headers)


async def _kept_alive(events):
    """Proxies close a connection on which nothing happens, so a comment line goes out during a silence."""
    async with aclosing(events):
        while True:
            upcoming = asyncio.ensure_future(anext(events, None))
            try:
                while not (await asyncio.wait({upcoming}, timeout=KEEP_ALIVE_SECONDS))[0]:
                    yield ": still here\n\n"
            finally:
                upcoming.cancel()
                await asyncio.wait({upcoming})
            if (found := upcoming.result()) is None:
                return
            yield found
