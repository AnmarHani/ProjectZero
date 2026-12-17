# SPDX-License-Identifier: AGPL-3.0-only

import os
from collections import defaultdict
from contextlib import contextmanager
from multiprocessing import get_context
from typing import NamedTuple

from django.db import connection, transaction

from orgdesk.tests.canary.allow import ALLOW

MOST_PROCESSES = 6

# What the processes of a sweep have from the one that started them.
_clients, _calls = {}, []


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


@contextmanager
def sweeper(clients, calls):
    """Gives a function that lets people make calls: `ask_all(people, change, only)` answers `{(person, call): Answer}`.
    `change()` is made before and undone afterwards, and `only(person, call)` leaves calls out.

    Several processes share the people among themselves. Each has its own copy of the database, so that none waits for
    what another one has written and not undone yet."""
    global _clients, _calls
    _clients, _calls = clients, calls
    fork, marked = get_context("fork"), connection.settings_dict["NAME"]
    copies, free = [f"{marked}_{number}" for number in range(_processes())], fork.SimpleQueue()
    for name in copies:
        copy_database(marked, name)
        free.put(name)

    def ask_all(people=clients, change=None, only=lambda person, call: True):
        asked = {person: [number for number, call in enumerate(calls) if only(person, call)] for person in people}
        found, same = {}, {}
        for person, answers in pool.imap_unordered(_ask_as, [(person, asked[person], change) for person in people]):
            for number, answer in zip(asked[person], answers, strict=True):
                # Most people get the same refusals.
                found[person, calls[number]] = same.setdefault(answer, answer)
        return found

    with fork.Pool(len(copies), _begin, [free]) as pool:
        yield ask_all
    for name in copies:
        drop_database(name)


def _processes():
    """Each needs about 350 MB, and other programs want to go on."""
    with open("/proc/meminfo") as lines:
        free = next(int(line.split()[1]) // 1024 for line in lines if line.startswith("MemAvailable"))
    return max(1, min(MOST_PROCESSES, os.cpu_count(), (free - 1500) // 350))


def _begin(free):
    connection.settings_dict["NAME"] = free.get()


def _ask_as(task):
    person, asked, change = task
    with transaction.atomic():
        if change:
            change()
        answers = [ask(_clients[person], _calls[number]) for number in asked]
        transaction.set_rollback(True)
    return person, answers


def copy_database(name, to):
    """Nobody may be connected to it meanwhile, so the connection of this process is closed."""
    drop_database(to)
    connection.close()
    with connection._nodb_cursor() as cursor:
        cursor.execute(f'CREATE DATABASE "{to}" TEMPLATE "{name}"')


def drop_database(name):
    with connection._nodb_cursor() as cursor:
        cursor.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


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
