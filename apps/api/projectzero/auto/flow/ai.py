# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Steps that ask the organization's AI server, with the limits of the person the flow runs as.

What the model answers is data. It can fill in the values that the step names and choose one of the ways that are
there, and nothing else. What the flow read stands apart from what the step asks for, because it can come from
somebody outside."""

import asyncio
import json
from contextlib import aclosing

from asgiref.sync import async_to_sync

from projectzero.ai import budget, client, config, limits, prompts
from projectzero.ai.clean import Cleaner
from projectzero.ai.connection_models import CAPABILITY_ACTIONS
from projectzero.auto.flow import steps, values
from projectzero.auto.flow.steps import OUTSIDE, Done, Failed, Field
from projectzero.auto.registry import Bad

SECONDS_IN_LINE, SECONDS = 120, 300
LONGEST = 32 * 1024
MOST_TOKENS = 1500
ABOUT = Field("about", "long_text", required=True, templated=True, most=20000)
TYPES = ("text", "number", "date", "switch")


def _off(user_id, place):
    return None if config.for_capability(CAPABILITY_ACTIONS)["enabled"] else "ai_off"


def _ask(ctx, kind, about, read, *, schema=None, asked="", **parts):
    """What `read` makes of the answer. It raises `ValueError` for one that it cannot use, and gets one more."""
    settings = config.for_capability(CAPABILITY_ACTIONS)
    language = prompts.language_of(asked or about)
    build = {"extra": settings["extra_instructions"], "language": language, **parts}
    room = settings["context_tokens"] - budget.estimate(prompts.step(kind, "", **build)[0]["content"]) - 100
    # Half of what is left is for the answer, as far as it can use it.
    kept = min(room // 2, MOST_TOKENS)
    if kept < 50:
        raise Bad("text_too_long")
    messages = prompts.step(kind, budget.cut(about, room - kept), **build)
    limits.check_hourly(ctx.author.id)
    try:
        return async_to_sync(_answered)(ctx.author.id, settings, messages, kept, schema, read)
    except client.AiError as error:
        raise Failed("too_slow" if error.code == "cut_short" else error.code) from None


async def _answered(user_id, settings, messages, most_tokens, schema, read):
    try:
        async with asyncio.timeout(SECONDS_IN_LINE):
            async with aclosing(limits.wait_for_place(user_id, settings["parallel"])) as line:
                async for _ in line:
                    pass
    except TimeoutError:
        raise Failed("ai_busy") from None
    try:
        async with asyncio.timeout(SECONDS), limits.held(user_id):
            for _ in range(2):
                answer = ""
                async with aclosing(client.stream(messages, most_tokens, schema=schema, settings=settings)) as pieces:
                    async for piece in pieces:
                        answer += piece
                        if len(answer) > LONGEST:
                            raise Failed("ai_unreadable")
                try:
                    return read(answer)
                except (ValueError, RecursionError):
                    messages = [{**messages[0], "content": messages[0]["content"] + "\nJSON only."}, messages[1]]
    except TimeoutError:
        raise Failed("too_slow") from None
    raise Failed("ai_unreadable")


def _clean(text, sent):
    cleaner = Cleaner(sent)
    return (cleaner.feed(text) + cleaner.rest()).strip()


def _plain(*keys):
    """These settings go to the model as an instruction, so no value from an earlier step may be in them."""

    def check(place, user_id, params):
        for key in keys:
            if values.is_templated(params[key]):
                raise Bad("no_values_here", key)

    return check


@steps.register(
    "ai_write",
    "ai",
    icon="sparkles",
    effect=OUTSIDE,
    available=_off,
    check=_plain("instruction"),
    fields=(
        Field("instruction", "long_text", required=True, most=2000),
        Field("about", "long_text", templated=True, most=20000),
        Field("style", "choice", required=True, default="plain", options=("plain", "friendly", "formal", "brief")),
    ),
    sample={"text": "A short answer"},
)
def write(ctx, params):
    asked, about = params["instruction"], params["about"]

    def read(answer):
        text = _clean(answer, f"{asked}\n{about}")
        if not text:
            raise ValueError
        return {"text": text}

    return _ask(ctx, "write", about, read, asked=asked, instruction=asked, style=params["style"])


def _check_names(place, user_id, params):
    _plain("fields")(place, user_id, params)
    names = [row["name"].strip() for row in params["fields"]]
    if len(set(names)) != len(names):
        raise Bad("twice", "fields")


@steps.register(
    "ai_extract",
    "ai",
    icon="text-search",
    effect=OUTSIDE,
    available=_off,
    check=_check_names,
    fields=(
        ABOUT,
        Field(
            "fields",
            "rows",
            required=True,
            most=20,
            item_fields=(
                Field("name", "text", required=True, most=60),
                Field("type", "choice", required=True, default="text", options=TYPES),
                Field("description", "text", most=300),
            ),
        ),
    ),
)
def extract(ctx, params):
    about = params["about"]
    wanted = {row["name"].strip(): (row["type"], row["description"]) for row in params["fields"]}
    words = prompts.VALUE_TYPES[prompts.language_of(about)]
    lines = "\n".join(
        f"- {json.dumps(name, ensure_ascii=False)} ({words[type]}){f': {told}' if told else ''}"
        for name, (type, told) in wanted.items()
    )

    def read(answer):
        found = json.loads(answer)
        if not isinstance(found, dict):
            raise ValueError
        return {name: _value(found.get(name), type, about) for name, (type, _) in wanted.items()}

    forms = {"number": "number", "switch": "boolean"}
    keys = {name: {"type": [forms.get(type, "string"), "null"]} for name, (type, _) in wanted.items()}
    return _ask(ctx, "extract", about, read, schema=prompts._form(keys, *keys), lines=lines)


def _value(found, type, sent):
    """The value when it has the wanted type. Anything else is nothing."""
    match type:
        case "number":
            return values.plain(values.number(found))
        case "switch":
            return found if isinstance(found, bool) else None
        case "date":
            when = values.moment(found)
            return when and when.isoformat()
    return _clean(found, sent) or None if isinstance(found, str) else None


@steps.register(
    "ai_choose",
    "ai",
    icon="list-checks",
    effect=OUTSIDE,
    ports=("else",),
    ports_from="choices",
    available=_off,
    check=_plain("instruction", "choices"),
    fields=(ABOUT, Field("choices", "cases", required=True), Field("instruction", "long_text", most=1000)),
    sample={"choice": "Website", "key": "c1"},
)
def choose(ctx, params):
    choices = params["choices"]
    lines = [f"{number}. {values.as_text(choice['is'])[:300]}" for number, choice in enumerate(choices, 1)]
    if params["instruction"]:
        lines.append(params["instruction"])

    def read(answer):
        found = json.loads(answer)
        number = found.get("choice") if isinstance(found, dict) else None
        if isinstance(number, bool) or not isinstance(number, int) or not 0 <= number <= len(choices):
            raise ValueError
        if not number:
            return Done({"choice": None, "key": "else"}, "else")
        chosen = choices[number - 1]
        return Done({"choice": chosen["is"], "key": chosen["key"]}, chosen["key"])

    form = prompts._form({"choice": {"type": "integer", "enum": list(range(len(choices) + 1))}}, "choice")
    return _ask(ctx, "choose", params["about"], read, schema=form, lines="\n".join(lines))
