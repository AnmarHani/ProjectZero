# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The shape of a flow: what belongs together, what comes before what, and what is wrong with it."""

import re
from collections import defaultdict

from projectzero.auto.flow import check, steps, values
from projectzero.auto.registry import Bad

MOST_NODES = 100
MOST_EDGES = 200
MOST_TRIGGERS = 5
MOST_LOOPS = 3
LARGEST = 512 * 1024
EACH = "each"
ON_ERROR = ("stop", "continue", "path")
ROOTS = frozenset(("trigger", "steps", "loop", "run", "now", "today", "org"))
_ID = re.compile(r"n[1-9]\d{0,8}")


def clean(raw):
    """The graph as it is stored. `Bad` for what is not even a graph: everything else can be saved and put right
    later."""
    if not isinstance(raw, dict) or not isinstance(raw.get("nodes"), list) or not isinstance(raw.get("edges"), list):
        raise Bad("bad_graph", "graph")
    if len(raw["nodes"]) > MOST_NODES:
        raise Bad("too_many_steps", "graph.nodes")
    if len(raw["edges"]) > MOST_EDGES:
        raise Bad("too_many_lines", "graph.edges")
    raw = values.storable(raw, 20)
    if values.weight(raw) > LARGEST:
        raise Bad("graph_too_large", "graph")
    nodes = {}
    for i, node in enumerate(raw["nodes"]):
        made = _node(node, f"graph.nodes.{i}")
        if made["id"] in nodes:
            raise Bad("bad_graph", f"graph.nodes.{i}.id")
        nodes[made["id"]] = made
    edges = []
    for i, edge in enumerate(raw["edges"]):
        ends = (edge.get("from"), edge.get("to")) if isinstance(edge, dict) else (None,)
        if not all(isinstance(end, str) and end in nodes for end in ends):
            raise Bad("bad_graph", f"graph.edges.{i}")
        port = edge.get("port", steps.NEXT)
        if not isinstance(port, str) or not 1 <= len(port) <= 40:
            raise Bad("bad_graph", f"graph.edges.{i}.port")
        made = {"from": edge["from"], "port": port, "to": edge["to"]}
        if made not in edges:
            edges.append(made)
    return {"nodes": list(nodes.values()), "edges": edges}


def _node(node, path):
    if not isinstance(node, dict):
        raise Bad("bad_graph", path)

    def part(key, default, kind, most=None):
        value = node.get(key, default)
        if not isinstance(value, kind) or isinstance(value, bool) and kind is not bool:
            raise Bad("bad_graph", f"{path}.{key}")
        if most and len(value) > most:
            raise Bad("bad_text", f"{path}.{key}")
        return value

    if not _ID.fullmatch(part("id", None, str)):
        raise Bad("bad_graph", f"{path}.id")
    retry = part("retry", {}, dict)
    found = {
        "id": node["id"],
        "kind": part("kind", None, str, 40),
        "name": part("name", "", str, 100).strip(),
        "x": round(part("x", 0, (int, float)), 1),
        "y": round(part("y", 0, (int, float)), 1),
        "params": part("params", {}, dict),
        "on_error": part("on_error", "stop", str),
        "retry": {"times": retry.get("times", 0), "seconds": retry.get("seconds", 60)},
        "off": part("off", False, bool),
        "note": part("note", "", str, 2000),
    }
    for key, least, most in (("times", 0, 3), ("seconds", 10, 3600)):
        if type(found["retry"][key]) is not int or not least <= found["retry"][key] <= most:
            raise Bad("out_of_range", f"{path}.retry.{key}")
    if found["on_error"] not in ON_ERROR:
        raise Bad("bad_value", f"{path}.on_error")
    return found


class Graph:
    """A stored graph with what one asks of it. A kind that is no longer registered is a step without ports."""

    def __init__(self, stored):
        self.stored = stored or {"nodes": [], "edges": []}
        self.nodes = {node["id"]: node for node in self.stored["nodes"]}
        self.specs = {id: steps.get(node["kind"]) for id, node in self.nodes.items()}
        self.edges = self.stored["edges"]
        self._out = defaultdict(list)
        self._into = defaultdict(list)
        for edge in self.edges:
            self._out[edge["from"]].append(edge)
            self._into[edge["to"]].append(edge)

    def triggers(self):
        return [id for id, spec in self.specs.items() if spec and spec.is_trigger]

    def starts(self):
        """The triggers that can start it."""
        return [id for id in self.triggers() if not self.nodes[id]["off"]]

    def is_loop(self, id):
        return bool(self.specs[id]) and EACH in self.specs[id].ports

    def after(self, id, port):
        return [edge["to"] for edge in self._out[id] if edge["port"] == port]

    def reach(self, *ids, into_loops=True):
        """Everything after these steps, without them. `into_loops=False` stays in the same turn of the same loop."""
        found, waiting = set(), list(ids)
        while waiting:
            id = waiting.pop()
            for edge in self._out[id]:
                inner = edge["port"] == EACH and self.is_loop(id)
                if edge["to"] not in found and (into_loops or not inner):
                    found.add(edge["to"])
                    waiting.append(edge["to"])
        return found

    def before(self, id):
        found, waiting = set(), [id]
        while waiting:
            for edge in self._into[waiting.pop()]:
                if edge["from"] not in found:
                    found.add(edge["from"])
                    waiting.append(edge["from"])
        return found

    def body(self, loop):
        """The steps that a loop repeats."""
        first = self.after(loop, EACH)
        return {*first, *self.reach(*first)}

    def needed_for(self, id):
        """What a test up to this step runs: the steps that lead to it, and the whole of each loop that ended."""
        found = {id, *self.before(id)}
        for loop in [each for each in found if self.is_loop(each)]:
            if id not in self.body(loop):
                found |= self.body(loop)
        return found

    def in_order(self):
        """The steps from left to right, as a list shows them."""
        found, waiting = [], sorted(self.triggers(), key=self._place_of)
        while waiting:
            id = waiting.pop(0)
            if id not in found:
                found.append(id)
                waiting += sorted((edge["to"] for edge in self._out[id]), key=self._place_of)
        return found

    def kinds(self):
        return [self.nodes[id]["kind"] for id in self.in_order()]

    def _place_of(self, id):
        return self.nodes[id]["x"], self.nodes[id]["y"]

    def cycle(self):
        """A step that comes after itself, or None."""
        open_edges = {id: len(self._into[id]) for id in self.nodes}
        waiting = [id for id, count in open_edges.items() if not count]
        while waiting:
            id = waiting.pop()
            del open_edges[id]
            for edge in self._out[id]:
                open_edges[edge["to"]] -= 1
                if not open_edges[edge["to"]]:
                    waiting.append(edge["to"])
        # What only comes after a circle is still there too, and is not to blame.
        return next((id for id in open_edges if id in self.reach(id)), None)


def problems(stored, place, user_id):
    """`[(node or None, field or None, code)]`: everything that keeps the flow from being published."""
    graph = Graph(stored)
    found = _structure(graph)
    connected = {*graph.triggers(), *graph.reach(*graph.triggers())}
    for id, node in graph.nodes.items():
        spec = graph.specs[id]
        if not spec:
            found.append((id, None, "unknown_step"))
            continue
        if next(iter(place)) not in spec.places:
            found.append((id, None, "not_here"))
            continue
        # Whoever is not ready with a step turns it off.
        if node["off"]:
            continue
        if id not in connected:
            found.append((id, None, "not_connected"))
            continue
        if why := spec.available and spec.available(user_id, place):
            found.append((id, None, why))
        found += [(id, field, code) for field, code in _references(graph, id)]
        found += [(id, field, code) for field, code in check.problems(spec, node, place, user_id)]
    return list(dict.fromkeys(found))


def _structure(graph):
    found = []
    triggers = graph.triggers()
    if not graph.starts():
        found.append((None, None, "no_trigger"))
    elif len(triggers) > MOST_TRIGGERS:
        found.append((None, None, "too_many_triggers"))
    elif len(triggers) == len(graph.nodes):
        found.append((None, None, "no_steps"))
    if id := graph.cycle():
        return [*found, (id, None, "cycle")]
    for edge in graph.edges:
        id, spec = edge["from"], graph.specs[edge["from"]]
        if spec and edge["port"] not in steps.ports_of(spec, graph.nodes[id]):
            found.append((id, None, "unknown_port"))
        if edge["to"] in triggers:
            found.append((edge["to"], None, "into_trigger"))
    depth = defaultdict(int)
    for loop in filter(graph.is_loop, graph.nodes):
        body = graph.body(loop)
        for id in body:
            depth[id] += graph.is_loop(id)
            entries = [edge for edge in graph._into[id] if edge["from"] not in body]
            if any(edge["from"] != loop or edge["port"] != EACH for edge in entries):
                found.append((id, None, "enters_loop"))
    found += [(id, None, "too_deep") for id, loops in depth.items() if loops >= MOST_LOOPS]
    return found


def _references(graph, id):
    """What the texts of a step point at must exist, and must come before it."""
    node, count, before = graph.nodes[id], 0, graph.before(id)
    for key, value in node["params"].items():
        field = graph.specs[id].field(key)
        if field and field.type == "code":
            continue
        try:
            found = values.expressions(check.read(field, value))
        except Bad as bad:
            yield key, bad.code
            continue
        count += len(found)
        for path in {expression.path for expression in found if expression.path}:
            if path[0] not in ROOTS:
                yield key, "unknown_value"
            elif path[0] == "steps" and (len(path) < 2 or path[1] not in before):
                yield key, "step_not_before"
            elif path[0] == "loop" and not any(graph.is_loop(each) and id in graph.body(each) for each in before):
                yield key, "not_in_loop"
    if count > values.MOST_EXPRESSIONS:
        yield None, "too_many_expressions"
