# SPDX-License-Identifier: AGPL-3.0-only

from collections import defaultdict
from typing import NamedTuple

from django.db import transaction

from orgdesk.tests.canary.allow import ALLOW


class Answer(NamedTuple):
    status: int
    body: str
    headers: str


def ask(client, call):
    """Make one call and undo what it changed."""
    with transaction.atomic():
        response = client.generic(call.method, call.url, call.body, content_type="application/json")
        content = b"".join(response.streaming_content) if response.streaming else response.content
        transaction.set_rollback(True)
    return Answer(response.status_code, content.decode("utf-8", "replace"), str(response.headers))


def ask_all(clients, calls):
    return {(person, call): ask(client, call) for person, client in clients.items() for call in calls}


def leaks(canary, answers):
    """{(person, method and address): the fields shown to them that they may not see}"""
    found = defaultdict(set)
    closed = {
        person: [marker for marker, key in canary.markers.items() if person not in ALLOW[key]]
        for person in {person for person, _ in answers}
    }
    for (person, call), answer in answers.items():
        if "CANARY-" in answer.body or "CANARY-" in answer.headers:
            shown = [marker for marker in closed[person] if marker in answer.body or marker in answer.headers]
            if shown:
                found[person, call.name] |= {canary.fields[marker] for marker in shown}
    return dict(found)
