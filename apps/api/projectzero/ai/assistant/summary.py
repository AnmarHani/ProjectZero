# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Summarize one readable item. Publishing the summary is optional and starts unchecked."""

import uuid
from contextlib import aclosing

from asgiref.sync import sync_to_async

from projectzero.ai import config, summarize
from projectzero.ai.assistant import ask, change, do, refs, router, seal, sources
from projectzero.core.errors import Conflict, Invalid


def _prepare(user, body, emit):
    if not config.for_capability("text")["enabled"]:
        raise Conflict("ai_off", message_key="ai.ai_off")
    sentence = sources.sentence(body)
    named = set(router.ITEM_CODE.findall(sentence))
    if len(named) > 1 or not (named or body["where"].get("item")):
        raise Invalid("nothing_found", message_key="ai.nothing_found")
    targets = refs.find(user, sentence, body["where"], body["lines"])
    if len(targets) != 1 or targets[0].kind != "item":
        raise Invalid("nothing_found", message_key="ai.nothing_found")
    return targets[0], summarize.run(user, "item", targets[0].id, emit=emit)


async def summary(request, body, emit):
    user = request.user
    parts = []

    def collect(name, data):
        if name == "delta":
            parts.append(data["text"])
        return emit(name, data)

    target, stream = await sync_to_async(_prepare)(user, body, collect)
    async with aclosing(stream):
        async for event in stream:
            yield event
    if not parts or not (await sync_to_async(config.for_capability)("chat"))["allow_agentic"]:
        return
    action = await sync_to_async(change.comment)(user, target, "".join(parts))
    if not action or not action["can_run"]:
        return
    action["checked"] = False
    plan_id = uuid.uuid4()
    yield emit("plan", do._head(plan_id, None) | {"target": {"kind": "project", "id": str(target.project_id)}})
    yield emit("step", {"n": 1, "signed": seal.sign(user, plan_id, 1, action), **action})


ask.register_kind(router.SUMMARY, summary)
