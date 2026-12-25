// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { Graph, Kind, Port } from "../model";
import {
  addStep,
  changeParams,
  freshId,
  inOrder,
  lineKey,
  loopsAround,
  mayConnect,
  newStep,
  openEnd,
  outline,
  paste,
  pick,
  portsOf,
  removeSteps,
  spotAfter,
  stepOf,
  tidy,
} from "./graph";

const words = { error: "On error", empty: "Not set" };
const port = (key: string): Port => ({ key, label: key });
const kind = (name: string, ports: string[], more: Partial<Kind> = {}): Kind => ({
  kind: name,
  group: "logic",
  label: name,
  text: "",
  icon: "",
  trigger: false,
  about: null,
  ports: ports.map(port),
  ports_from: null,
  effect: "none",
  fields: [],
  sample: {},
  available: true,
  why: null,
  ...more,
});
const kinds = new Map(
  [
    kind("begin", ["next"], { group: "triggers", trigger: true }),
    kind("work", ["next"]),
    kind("if", ["yes", "no"]),
    kind("switch", ["else"], { ports_from: "cases" }),
    kind("loop", ["each", "done"]),
    kind("stop", []),
    kind("call", ["next", "error"], { ports_from: "branches" }),
  ].map((each) => [each.kind, each])
);
const split = (text: string) => text.split(",").flatMap((each) => (each.trim() ? [each.trim().split(" ")] : []));
/** `flow("n1 begin, n2 if", "n1 n2, n2:yes n3")` */
function flow(nodes: string, lines = ""): Graph {
  return {
    nodes: split(nodes).map(([id, name], i) => newStep(id, kinds.get(name)!, { x: i * 280, y: 0 })),
    edges: split(lines).map(([from, to]) => ({ from: from.split(":")[0], port: from.split(":")[1] ?? "next", to })),
  };
}
const lines = (graph: Graph) => graph.edges.map(lineKey).toString();
const places = (graph: Graph) => graph.nodes.map(({ id, x, y }) => `${id}@${x / 280},${y / 140}`).join(" ");

test("a step on a line stands between the two, and what follows makes room", () => {
  const graph = flow("n1 begin, n2 work, n3 work", "n1 n2, n2 n3");
  const next = addStep(graph, kinds, kinds.get("if")!, { line: graph.edges[0] }, "n4");
  assert.equal(lines(next), "n2:next:n3,n1:next:n4,n4:yes:n2");
  assert.equal(places(next), "n1@0,0 n2@2,0 n3@3,0 n4@1,0");
});

test("a step without a way out ends the line it was put on", () => {
  const graph = flow("n1 begin, n2 work", "n1 n2");
  assert.equal(lines(addStep(graph, kinds, kinds.get("stop")!, { line: graph.edges[0] }, "n3")), "n1:next:n3");
});

test("further branches start below the first one", () => {
  const graph = flow("n1 begin, n2 if, n3 work", "n1 n2, n2:yes n3");
  const next = addStep(graph, kinds, kinds.get("work")!, { after: { id: "n2", port: "no" } }, "n4");
  assert.equal(places(next), "n1@0,0 n2@1,0 n3@2,0 n4@2,1");
  assert.equal(lines(next), "n1:next:n2,n2:yes:n3,n2:no:n4");
});

test("another trigger starts the same steps", () => {
  const next = addStep(flow("n1 begin, n2 work", "n1 n2"), kinds, kinds.get("begin")!, {}, "n3");
  assert.equal(lines(next), "n1:next:n2,n3:next:n2");
  assert.equal(places(next), "n1@0,0 n2@1,0 n3@0,1");
});

test("the first trigger of a flow stands before its steps and starts them", () => {
  const next = addStep(flow("n1 work, n2 work", "n1 n2"), kinds, kinds.get("begin")!, {}, "n3");
  assert.equal(lines(next), "n1:next:n2,n3:next:n1");
  assert.equal(stepOf(next, "n3")!.x, -280);
});

test("a step chosen without a place goes to the open end", () => {
  const graph = flow("n1 begin, n2 if, n3 work", "n1 n2, n2:yes n3");
  assert.deepEqual(openEnd(graph, kinds), { id: "n3", port: "next" });
  assert.deepEqual(openEnd(graph, kinds, "n2"), { id: "n2", port: "no" });
  assert.equal(openEnd(flow(""), kinds), undefined);
});

test("what follows a call goes on where it worked, whatever other ways it has", () => {
  const graph = flow("n1 begin, n2 call, n3 work", "n1 n2");
  const branches = { branches: [{ key: "code_1", is: "404" }] };
  const call = { ...stepOf(graph, "n2")!, params: branches, on_error: "path" as const };
  const keys = portsOf(call, kinds.get("call"), words).map(({ key }) => key);
  assert.deepEqual(keys, ["code_1", "next", "error"]);
  assert.deepEqual(openEnd({ ...graph, nodes: [graph.nodes[0], call] }, kinds, "n2"), { id: "n2", port: "next" });
  const next = addStep(graph, kinds, kinds.get("call")!, { line: graph.edges[0] }, "n4");
  assert.equal(lines(next), "n1:next:n4,n4:next:n2");
});

test("a step is added after another one on its open way, or else before the next one", () => {
  const graph = flow("n1 begin, n2 if, n3 work, n4 stop", "n1 n2, n2:yes n3, n3 n4");
  const after = (id: string) => spotAfter(graph, kinds, stepOf(graph, id)!);
  assert.deepEqual(after("n2"), { after: { id: "n2", port: "no" } });
  assert.deepEqual(after("n3"), { line: { from: "n3", port: "next", to: "n4" } });
  assert.equal(after("n4"), null);
});

test("no line goes back, into a trigger, to itself or twice", () => {
  const graph = flow("n1 begin, n2 work, n3 work", "n1 n2, n2 n3");
  const may = (from: string, to: string) => mayConnect(graph, kinds, { from, port: "next", to });
  assert.deepEqual(
    [may("n1", "n3"), may("n3", "n2"), may("n2", "n1"), may("n2", "n2"), may("n1", "n2")],
    [true, false, false, false, false]
  );
});

test("taking out a plain step closes its line, and taking out a branch does not", () => {
  const graph = flow("n1 begin, n2 work, n3 if, n4 work", "n1 n2, n2 n3, n3:yes n4");
  assert.equal(lines(removeSteps(graph, ["n2"])), "n3:yes:n4,n1:next:n3");
  assert.equal(lines(removeSteps(graph, ["n3"])), "n1:next:n2");
  assert.equal(lines(removeSteps(graph, ["n2", "n3"])), "");
});

test("copies have their own IDs, also in their texts", () => {
  const graph = flow("n1 begin, n2 work, n7 work", "n1 n2, n2 n7");
  graph.nodes[2].params = { text: "steps.n2 {{ steps.n2.task.title }} {{ steps.n1.by }}", people: ["{{steps.n2.x}}"] };
  const made = paste(graph, pick(graph, ["n2", "n7"]), freshId(graph));
  assert.deepEqual(made.ids, ["n8", "n9"]);
  assert.equal(lines(made.graph), "n1:next:n2,n2:next:n7,n8:next:n9");
  assert.deepEqual(stepOf(made.graph, "n9")!.params, {
    text: "steps.n8 {{ steps.n8.task.title }} {{ steps.n1.by }}",
    people: ["{{steps.n8.x}}"],
  });
  assert.equal(stepOf(made.graph, "n8")!.y, 140);
});

const cases = (...keys: string[]) => ({ cases: keys.map((key) => ({ key, is: key })) });
test("a case that is gone takes its line with it", () => {
  const graph = flow("n1 begin, n2 switch, n3 work", "n1 n2, n2:a n3");
  const more = changeParams(graph, "n2", cases("a", "b"), kinds.get("switch"));
  assert.equal(lines(more), "n1:next:n2,n2:a:n3");
  assert.equal(lines(changeParams(more, "n2", cases("b"), kinds.get("switch"))), "n1:next:n2");
});

test("loops are found from the outside to the inside", () => {
  const graph = flow("n1 begin, n2 loop, n3 loop, n4 work, n5 work", "n1 n2, n2:each n3, n3:each n4, n2:done n5");
  assert.deepEqual(loopsAround(graph, kinds, "n4"), ["n2", "n3"]);
  assert.deepEqual(loopsAround(graph, kinds, "n5"), []);
});

test("tidying puts steps in columns and branches on lanes of their own", () => {
  const graph = flow("n1 begin, n2 if, n3 work, n4 work, n5 work", "n1 n2, n2:yes n3, n2:no n4, n3 n5, n4 n5");
  const messy = { ...graph, nodes: graph.nodes.map((step) => newStep(step.id, kinds.get(step.kind)!, { x: 0, y: 7 })) };
  assert.equal(places(tidy(messy, kinds)), "n1@0,0 n2@1,0 n3@2,0 n4@2,1 n5@3,0");
  assert.equal(stepOf(tidy(messy, kinds, { n2: 200 }), "n4")!.y, 240);
});

test("the list says where a branch goes on instead of showing a step twice", () => {
  const graph = flow("n1 begin, n2 if, n3 work, n4 work, n5 work", "n1 n2, n2:yes n3, n3 n5, n4 n5, n2:no n4");
  const read = outline(graph, kinds, words).map((entry) => {
    const what =
      entry.type === "step" ? entry.step.id : entry.type === "port" ? `:${entry.port.key}` : `>${entry.line.to}`;
    return `${entry.depth}${what}${entry.type === "port" && !entry.line ? "?" : ""}`;
  });
  assert.deepEqual(read, ["0n1", "0n2", "1:yes", "1n3", "1n5", "1:next?", "1:no", "1n4", "1>n5"]);
});

test("steps that nothing leads to are listed last", () => {
  const order = inOrder(flow("n3 work, n1 begin, n2 work", "n1 n2"), kinds).map(({ id }) => id);
  assert.deepEqual(order, ["n1", "n2", "n3"]);
});
