# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The shape of a flow, and that whatever is sent as one is refused in words or kept."""

import pytest

from projectzero.auto.flow import check, graph, steps
from projectzero.auto.registry import Bad
from projectzero.tests.flows import graph as lines
from projectzero.tests.flows import node

pytestmark = pytest.mark.unit

START = node("n1", "manual")
HOSTILE = [
    0, -1, 1.5, True, "", " ", "x", "{{", "{{ a }}", "\0", "group:", "group:nothing", "9" * 400, "x" * 70000,
    [], [[]], [None], ["x"], [{}], [{"key": []}], [{"key": {}, "value": {}}], [{"key": "a", "is": []}], [1] * 1000,
    {}, {"id": []}, {"person": 1}, {"all": 1}, {"all": [1]}, {"all": [{"op": []}]}, {"any": [{"left": 1, "op": "is"}]},
    {"projects": []}, {"projects": ["x"]}, {"projects": 1}, {"everywhere": False}, {"unit": [], "amount": 1},
    {"unit": "days", "amount": {}}, {"unit": "days", "amount": 10**400}, {"and": [{"a": 1}]}, {"name__in": 1},
]  # fmt: skip


def codes(*nodes, wanted=None):
    found = [(id, code) for id, _, code in graph._structure(graph.Graph(graph.clean(lines(*nodes, lines=wanted))))]
    return found


def test_a_graph_is_stored_in_one_form():
    kept = graph.clean(
        {
            "nodes": [{"id": "n1", "kind": "manual", "x": 1.26, "more": 1}, {"id": "n2", "kind": "gone"}],
            "edges": [{"from": "n1", "to": "n2"}, {"from": "n1", "port": "next", "to": "n2"}],
            "more": 1,
        }
    )
    assert kept["edges"] == [{"from": "n1", "port": "next", "to": "n2"}]
    assert kept["nodes"][0] == {**node("n1", "manual"), "x": 1.3}
    assert graph.clean(kept) == kept


@pytest.mark.parametrize(
    "raw, code",
    [
        (None, "bad_graph"),
        ([], "bad_graph"),
        ({"nodes": {}, "edges": []}, "bad_graph"),
        ({"nodes": [1], "edges": []}, "bad_graph"),
        ({"nodes": [{"id": "1", "kind": "stop"}], "edges": []}, "bad_graph"),
        ({"nodes": [{"id": "n1", "kind": 1}], "edges": []}, "bad_graph"),
        ({"nodes": [{"id": "n1", "kind": "stop"}] * 2, "edges": []}, "bad_graph"),
        ({"nodes": [{"id": "n1", "kind": "stop", "x": True}], "edges": []}, "bad_graph"),
        ({"nodes": [{"id": "n1", "kind": "stop", "x": float("inf")}], "edges": []}, "bad_graph"),
        ({"nodes": [{"id": "n1", "kind": "stop"}], "edges": [{"from": "n1", "to": "n2"}]}, "bad_graph"),
        ({"nodes": [{"id": "n1", "kind": "stop"}], "edges": [{"from": [], "to": "n1"}]}, "bad_graph"),
        ({"nodes": [{"id": "n1", "kind": "stop"}], "edges": [{"from": "n1", "to": "n1", "port": ""}]}, "bad_graph"),
        ({"nodes": [{"id": "n1", "kind": "stop", "name": "x" * 101}], "edges": []}, "bad_text"),
        ({"nodes": [{"id": "n1", "kind": "stop", "on_error": "x"}], "edges": []}, "bad_value"),
        ({"nodes": [{"id": "n1", "kind": "stop", "retry": {"times": 9}}], "edges": []}, "out_of_range"),
        ({"nodes": [{"id": "n1", "kind": "stop", "retry": {"seconds": True}}], "edges": []}, "out_of_range"),
        ({"nodes": [{}] * 101, "edges": []}, "too_many_steps"),
        ({"nodes": [], "edges": [{}] * 201}, "too_many_lines"),
        ({"nodes": [{"id": "n1", "kind": "stop", "params": {"a": "x" * 600000}}], "edges": []}, "graph_too_large"),
    ],
)
def test_what_is_not_a_graph(raw, code):
    with pytest.raises(Bad) as refused:
        graph.clean(raw)
    assert refused.value.code == code and refused.value.path.startswith("graph")


def test_the_structure():
    wait, loop, stop = (lambda id, kind=kind: node(id, kind) for kind in ("wait", "for_each", "stop"))
    assert codes(wait("n1"), wait("n2")) == [(None, "no_trigger")]
    assert codes({**START, "off": True}, wait("n2")) == [(None, "no_trigger")]
    assert codes(START) == [(None, "no_steps")]
    assert (None, "too_many_triggers") in codes(*(node(f"n{i}", "manual") for i in range(1, 7)), wait("n7"))
    [(id, code)] = codes(START, wait("n2"), wait("n3"), wait("n4"), wanted="n1 n2, n2 n3, n3 n2, n3 n4")
    assert code == "cycle" and id in ("n2", "n3")
    two = START, wait("n2"), node("n3", "manual")
    assert codes(*two, wanted="n1 n2, n2:gone n3") == [("n2", "unknown_port"), ("n3", "into_trigger")]
    assert codes(START, stop("n2"), wait("n3")) == [("n2", "unknown_port")]
    # The way out for errors is there when it was asked for.
    assert codes(START, wait("n2"), stop("n3"), wanted="n1 n2, n2:error n3") == [("n2", "unknown_port")]
    assert codes(START, {**wait("n2"), "on_error": "path"}, stop("n3"), wanted="n1 n2, n2:error n3") == []
    inside = (START, loop("n2"), wait("n3"), wait("n4"))
    assert codes(*inside, wanted="n1 n2, n2:each n3, n3 n4") == []
    assert codes(*inside, wanted="n1 n2, n2:each n3, n3 n4, n2:done n4") == [("n4", "enters_loop")]
    assert codes(*inside, wanted="n1 n2, n1 n4, n2:each n3, n3 n4") == [("n4", "enters_loop")]
    nested = (START, *(loop(f"n{i}") for i in range(2, 6)))
    three, four = "n1 n2, n2:each n3, n3:each n4", "n1 n2, n2:each n3, n3:each n4, n4:each n5"
    assert codes(*nested[:4], wanted=three) == [] and codes(*nested, wanted=four) == [("n5", "too_deep")]


def test_the_largest_graph_takes_no_time():
    import time

    nodes = [START, *(node(f"n{i}", "if") for i in range(2, 101))]
    both = ", ".join(f"n{i}:yes n{i + 1}, n{i}:no n{i + 1}" for i in range(2, 100))
    began = time.monotonic()
    assert codes(*nodes, wanted=f"n1 n2, {both}") == []
    assert time.monotonic() - began < 1


def test_every_setting_survives_everything(db, workspace, make_user):
    """Whatever is sent, a setting is kept or refused with a code that has a text."""
    from projectzero.core import i18n

    user, place = make_user("sara@example.com"), {"organization": True}
    texts = {key.partition(".")[2] for key in (*i18n.catalogue("en", "flows"), *i18n.catalogue("en", "automation"))}
    told = set()
    for spec in steps.KINDS.values():
        for field in spec.fields:
            for value in HOSTILE:
                each = graph.clean({"nodes": [node("n2", spec.kind, **{field.key: value})], "edges": []})["nodes"][0]
                told |= {code for _, code in check.problems(spec, each, place, user.id)}
                try:
                    check.finished(spec, each, place, user.id, lambda path: value)
                except Bad as bad:
                    told.add(bad.code)
    assert told and told <= texts, told - texts
