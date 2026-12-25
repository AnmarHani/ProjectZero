# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Record the assistant's actual SSE and provider requests, using each sweep worker's private database."""

import json
from dataclasses import replace

from projectzero.tests.ai import put
from projectzero.tests.canary.allow import MODEL_ALLOW
from projectzero.tests.canary.assistant import SENTENCES, ask
from projectzero.tests.canary.sweep import Answer, leaks


def enable():
    url = "http://canary.invalid/v1"
    put(
        LLM_ENABLED="1",
        LLM_BASE_URL=url,
        LLM_MODEL="plan",
        LLM_PARALLEL="10",
        LLM_PER_PERSON_HOURLY="1000",
        LLM_LAST_TEST=json.dumps({"address": url, "model": "plan", "schema_ok": True}),
    )


def capture(person, client, canary):
    enable()
    answers, tokens = {}, {}
    for case in SENTENCES:
        base, _, side = case.name.partition(":")
        if base == "follow-up":
            case = replace(case, plan=tokens.get(side, ()))
        events, bodies = ask(client, case, canary)
        if base == "new-task" and isinstance(events, list):
            tokens[side] = tuple(data["signed"] for event, data in events if event == "step")
        answers[case.name] = events, bodies
    return answers


def check_visibility(canary, answers):
    screens, models = {}, {}
    for person, results in answers.items():
        for case in SENTENCES:
            if case.name not in results:
                continue
            events, bodies = results[case.name]
            screens[person, case] = Answer(200, json.dumps(events, ensure_ascii=False), "")
            models[person, case] = Answer(200, json.dumps(bodies, ensure_ascii=False), "")
    assert not leaks(canary, models, MODEL_ALLOW), "private marker sent to model"
    assert not leaks(canary, screens), "private marker in assistant response"
