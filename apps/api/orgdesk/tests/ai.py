# SPDX-License-Identifier: AGPL-3.0-only

"""What the tests of every address that streams an answer need."""

import asyncio
import json
import time

from asgiref.sync import async_to_sync
from django.test import AsyncClient

from plane.license.models import InstanceConfiguration


def put(**values):
    for key, value in values.items():
        InstanceConfiguration.objects.update_or_create(key=key, defaults={"value": value, "category": "AI"})


def call(user, url, body, *, when=lambda event: None, **headers):
    """`(response, events)` of a call as this person. `events` is None when the call was refused.

    `when(event)` is called after each event. The person goes away when it answers "leave".
    """
    browser = AsyncClient(headers=headers)
    browser.force_login(user)
    events, gone = [], asyncio.Event()

    async def read(response):
        async for chunk in response:
            assert chunk.endswith(b"\n\n")
            name, _, data = chunk.decode().strip().partition("\ndata: ")
            events.append((name.removeprefix("event: "), json.loads(data)) if data else name)
            if when(events[-1]) == "leave":
                gone.set()

    async def run():
        response = await browser.post(url, body, content_type="application/json")
        if not response.streaming:
            return response, None
        # As Django does it when the browser closes the connection.
        tasks = {asyncio.create_task(read(response)), asyncio.create_task(gone.wait())}
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in tasks:
            task.cancel()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for failed in (result for result in results if isinstance(result, Exception)):
            raise failed
        return response, events

    return async_to_sync(run)()


def left_by(fake_ai):
    """The models whose reader went away before the end. The fake server notices it a moment later."""
    until = time.monotonic() + 5
    while not fake_ai.left and time.monotonic() < until:
        time.sleep(0.02)
    return fake_ai.left
