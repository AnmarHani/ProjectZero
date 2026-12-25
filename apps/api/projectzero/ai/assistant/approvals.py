# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The caller's own approvals. Only a complete list of request numbers can produce a proposal."""

import re

from projectzero.ai.assistant import actions, sight
from projectzero.ai.spelling import DIGITS, SAME_LETTER, same_spelling

PLEASE = re.compile(r"^(?:please|من فضلك|لو سمحت|ارجو|يرجي|الرجاء)[ ,،]+")
COMMAND = re.compile(
    r"^(?:(?:(?:can|could|would) you (?:please )?|i (?:want|need) to )?approve\b"
    r"|(?:هل يمكنك |اريد )?(?:وافق|اوافق|اعتمد|اعتماد|الموافقه|موافقه)\b(?: علي\b)?)"
)
QUESTION = re.compile(
    (
        r"^(?:what|which|who|show|list|find|have|are|do|is|any|my|pending|requests?|approvals?|"
        r"can you|could you|ما|ماهي|ماذا|أي|هل|كم|وش|ايش|أظهر|أرني|اعرض|عرض|عندي|طلبات|الطلبات|موافقاتي|الموافقات)\b"
    ).translate(SAME_LETTER)
)
APPROVAL = re.compile(r"\b(?:approvals?|approve|[بل]?(?:ال|ل)?(?:موافق|اعتماد)\w*|اوافق)\b")
PREFIX = re.compile(r"^(?:(?:the )?requests?|(?:ال)?طلب(?:ات|ين|ان)?)(?: رقم)?\s+")
SEPARATOR = re.compile(r"\s*[,،;؛&]\s*(?:and |و\s*)?|\s+(?:and |و\s*)")
CODE = re.compile(r"[a-z0-9]{2,6}-[0-9]{1,10}")


def _line(text):
    return PLEASE.sub("", same_spelling(text)).rstrip(".!?؟ ")


def matches(text):
    line = _line(text)
    if COMMAND.match(line):
        return True
    if line in (
        "approvals",
        "موافقاتي",
        "الموافقات",
        "what is waiting for me",
        "what's waiting for me",
        "ما الذي ينتظرني",
    ):
        return True
    return bool(QUESTION.match(line) and APPROVAL.search(line))


def _references(line, limit):
    """Do not extract just the valid numbers from a partly understood instruction."""
    tail = COMMAND.sub("", line, count=1).strip(" :")
    codes = [PREFIX.sub("", part).removeprefix("#").translate(DIGITS) for part in SEPARATOR.split(tail)]
    if len(codes) > limit or not all(CODE.fullmatch(code) for code in codes):
        return []
    return list(dict.fromkeys(code.upper() for code in codes))


def available(user):
    return sight.has_approvals(user)


def review(user, text, limit):
    """Return either the selectable queue or a complete set of proposals in the order requested."""
    line = _line(text)
    command = bool(COMMAND.match(line))
    if command and (refs := _references(line, limit)):
        entries = sight.pending_approvals(user, limit + 1, refs)
        found = {row["ref"]: (row, before) for row, before in entries}
        if len(entries) == len(found) and set(found) == set(refs):
            return None, [
                actions.make("request.approve", {"comment": ""}, thing={"kind": "request", **row}, before=before)
                for row, before in (found[ref] for ref in refs)
            ]
    queue = sight.pending_approvals(user, limit + 1)
    return {
        "rows": [row for row, _ in queue[:limit]],
        "more": len(queue) > limit,
        "clarify": command,
    }, []
