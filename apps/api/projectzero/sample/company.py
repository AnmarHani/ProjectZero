# SPDX-License-Identifier: AGPL-3.0-only

"""The company while it is being made, and the list of what happens there."""

from dataclasses import dataclass, field
from datetime import datetime
from heapq import heapify, heappop, heappush
from itertools import count

from django.utils import timezone

from projectzero.core import jobs
from projectzero.org import audience
from projectzero.sample import people as cast
from projectzero.sample.clock import Days, at

ZONE = "Asia/Riyadh"
CURRENCY = "SAR"
# The first day of the week and the days they work, as `date.weekday` counts them.
WEEK = {"en": (0, [0, 1, 2, 3, 4]), "ar": (6, [6, 0, 1, 2, 3])}
FOUNDED = -70


@dataclass
class Company:
    language: str
    days: Days
    password: str
    say: object
    people: dict = field(default_factory=dict)
    departments: dict = field(default_factory=dict)
    # Key of the department -> its request types, in the order of the ready-made file.
    types: dict = field(default_factory=dict)
    projects: dict = field(default_factory=dict)
    # `(project, task)` -> ID of the task.
    tasks: dict = field(default_factory=dict)
    story: list = field(default_factory=list)
    count: object = field(default_factory=count)
    now: datetime = field(default_factory=timezone.now)

    def t(self, pair):
        """A text in the language of this company."""
        return pair[self.language == "ar"] if isinstance(pair, tuple) else pair

    def head(self, department):
        """Who manages it."""
        return self.people[cast.DEPARTMENTS[department][1]]

    def then(self, moment, act, *given):
        """Something that happens at that moment, or not at all when it is still to come."""
        if moment <= self.now:
            heappush(self.story, (moment, next(self.count), act, given))

    def play(self):
        """What happens may bring something else about later on."""
        heapify(self.story)
        while self.story:
            moment, _, act, given = heappop(self.story)
            with at(moment):
                act(self, *given)
            # What follows from it, and reminders, response times and automations whose time has come.
            with at(moment):
                jobs.run_due()


def only(company, *keys):
    """An audience of these people."""
    return audience.make([{"kind": "person", "id": company.people[key].id} for key in keys])
