# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What a step knows while it runs: whose rights it has, where it is, and what the steps before it gave."""

from datetime import timedelta
from functools import cached_property

from django.utils import timezone

from projectzero.auto.flow import data, values
from projectzero.auto.flow_models import Step
from projectzero.core import i18n, zones
from projectzero.org.workspace import the_workspace

LONGEST = timedelta(days=30)


def turns_of(path):
    """`"n3:0/n7:2"` as `[("n3", 0, ""), ("n7", 2, "n3:0")]`: the loop, the turn, and where the loop itself is."""
    found, above = [], ""
    for part in filter(None, path.split("/")):
        loop, _, turn = part.partition(":")
        found.append((loop, int(turn), above))
        above = f"{above}/{part}" if above else part
    return found


class Context:
    def __init__(self, run, node, path=""):
        self.run, self.node, self.path = run, node, path
        self.rule, self.author, self.preview = run.rule, run.author, run.preview
        self.place = run.rule.place
        # Set just before the step is called, for what it saves next to its row.
        self.step = None
        self._read = {}

    @cached_property
    def locale(self):
        return i18n.locale_of(self.author)

    @cached_property
    def latest(self):
        """A run waits no longer than this."""
        return self.run.started_at + LONGEST

    @cached_property
    def workspace_id(self):
        return the_workspace().id

    def find(self, path):
        """What an expression points at. Everything that is not there is None."""
        root, rest = path[0], path[1:]
        if root == "steps":
            return values.follow(self.output(rest[0]), rest[1:]) if rest else None
        if root == "loop":
            turns = turns_of(self.path)
            return values.follow(self._turn(*turns[-1]), rest) if turns else None
        return values.follow(self._root(root), rest)

    def _root(self, root):
        match root:
            case "trigger":
                return self.run.input
            case "run":
                address = data.address(f"automations/{self.rule.id}/?run={self.run.id}")
                return {"id": str(self.run.id), "url": address}
            case "now":
                return timezone.localtime(timezone=zones.organization()).replace(microsecond=0).isoformat()
            case "today":
                return zones.today().isoformat()
            case "org":
                return {"name": the_workspace().name}
        return None

    def output(self, node):
        """What a step gave, in this turn or before the loop. A loop that is still going on gives its current turn."""
        if node == self.run.trigger_node:
            return self.run.input
        turns = turns_of(self.path)
        for loop, turn, above in turns:
            if loop == node:
                return self._turn(loop, turn, above)
        if node not in self._read:
            paths = ["", *(f"{above}/{loop}:{turn}".lstrip("/") for loop, turn, above in turns)]
            rows = Step.objects.filter(run=self.run, node=node, path__in=paths, finished_at__isnull=False)
            self._read[node] = rows.order_by("-attempt").values_list("output", flat=True).first()
        return self._read[node]

    def _turn(self, loop, turn, above):
        key = (loop, above)
        if key not in self._read:
            rows = Step.objects.filter(run=self.run, node=loop, path=above)
            self._read[key] = (rows.values_list("output", flat=True).first() or {}).get("items") or []
        items = self._read[key]
        item = items[turn] if turn < len(items) else None
        return {"item": item, "index": turn, "number": turn + 1, "count": len(items)}
