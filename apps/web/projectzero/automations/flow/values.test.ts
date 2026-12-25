// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { Kind } from "../model";
import { newStep } from "./graph";
import { entriesOf, expression, follow, insideOf, onlyValue, partsOf, pathText, shortly, sourcesFor } from "./values";

const values = (text: string) => partsOf(text).flatMap((part) => (part.type === "value" ? [part] : []));

const line = (from: string, port: string, to: string) => ({ from, port, to });

test("a text falls apart into words and values", () => {
  const parts = partsOf("Hello {{ trigger.task.title | upper }}, see {{steps.n3.body['first name'][0]}}");
  assert.deepEqual(
    parts.map((part) => (part.type === "text" ? part.text : part.path)),
    ["Hello ", ["trigger", "task", "title"], ", see ", ["steps", "n3", "body", "first name", 0]]
  );
  assert.equal(values('{{ a | cut: 5 | default: "x }} y" }}')[0].filters, '| cut: 5 | default: "x }} y"');
});

test("what cannot be read is marked, and an open bracket is only text", () => {
  assert.deepEqual(
    ["{{ }}", "{{ a b }}", "{{ a | }}", "{{ .a }}"].map((text) => values(text)[0].broken),
    [true, true, true, true]
  );
  assert.deepEqual(partsOf("a {{ b"), [{ type: "text", text: "a {{ b" }]);
});

test("the parts give the same text again", () => {
  for (const text of ["", "a", "{{a}}{{ b }}", " x {{ a['}}'] }} y", "{{ a"])
    assert.equal(
      partsOf(text)
        .map((part) => (part.type === "text" ? part.text : part.raw))
        .join(""),
      text
    );
});

test("a path is written so that it reads the same", () => {
  for (const path of [["trigger", "a b", 2, 'say "hi"', "x-y"], ["today"]]) {
    assert.deepEqual(onlyValue(expression(path))?.path, path);
  }
  assert.equal(pathText(["steps", "n1", "first name"]), 'steps.n1["first name"]');
  assert.equal(onlyValue("{{ a }} b"), null);
  assert.equal(onlyValue(" {{ a }} ")?.raw, "{{ a }}");
});

test("a name on a list reads that part of each entry", () => {
  const data = { task: { people: [{ name: "Omar" }, { name: "Lina" }, {}] } };
  assert.deepEqual(follow(data, ["task", "people", "name"]), ["Omar", "Lina"]);
  assert.equal(follow(data, ["task", "people", 0, "name"]), "Omar");
  assert.equal(follow(data, ["task", "constructor"]), undefined);
  assert.equal(shortly(data.task.people), "Omar, Lina");
});

test("the picker shows the inside of a list by its first entry", () => {
  const [tasks, count] = entriesOf({ tasks: [{ id: "1", title: "Desk" }], count: 1, _preview: true }, ["steps", "n2"]);
  assert.deepEqual([tasks.isOpenable, count.isOpenable], [true, false]);
  assert.deepEqual(
    insideOf(tasks).map(({ path, value }) => [pathText(path), value]),
    [["steps.n2.tasks.title", "Desk"]]
  );
});

test("a step chooses from the current entry, from what started it all, and then from the nearest step", () => {
  const kind = (name: string, ports: string[], sample: object, trigger = false) =>
    ({ kind: name, trigger, ports: ports.map((key) => ({ key, label: key })), fields: [], sample }) as unknown as Kind;
  const kinds = new Map(
    [
      kind("begin", ["next"], { task: { title: "Desk" } }, true),
      kind("find", ["next"], { tasks: [{ title: "Example" }] }),
      kind("for_each", ["each", "done"], { count: 1 }),
      kind("work", ["next"], { task: { title: "Made" } }),
    ].map((each) => [each.kind, each])
  );
  const nodes = ["begin", "find", "for_each", "work", "work"].map((name, i) =>
    newStep(`n${i + 1}`, kinds.get(name)!, { x: i * 280, y: 0 })
  );
  nodes[2].params = { list: "{{ steps.n2.tasks }}" };
  const edges = [1, 2, 3, 4].map((i) => ({ from: `n${i}`, port: i === 3 ? "each" : "next", to: `n${i + 1}` }));
  const sources = sourcesFor({ nodes, edges }, kinds, "n5", new Map([["n2", { tasks: [{ title: "Real" }] }]]));
  assert.deepEqual(
    sources.map(({ key, isSample }) => [key, isSample]),
    [
      ["loop", true],
      ["n1", true],
      ["n4", true],
      ["n2", false],
    ]
  );
  assert.deepEqual(follow(sources[0].data, ["item", "title"]), "Real");
});

test("what only a failure leads to gets the reason, and what success leads to does not", () => {
  const kind = (name: string, ports: string[], sample: object, trigger = false) =>
    ({ kind: name, trigger, ports: ports.map((key) => ({ key, label: key })), fields: [], sample }) as unknown as Kind;
  const kinds = new Map(
    [
      kind("begin", ["next"], {}, true),
      kind("call", ["next", "error"], { status: 200 }),
      kind("work", ["next"], {}),
    ].map((each) => [each.kind, each])
  );
  const nodes = ["begin", "call", "work", "work", "work"].map((name, i) =>
    newStep(`n${i + 1}`, kinds.get(name)!, { x: 0, y: 0 })
  );
  const edges = [
    line("n1", "next", "n2"),
    line("n2", "next", "n3"),
    line("n2", "error", "n4"),
    line("n3", "next", "n5"),
    line("n4", "next", "n5"),
  ];
  const read = (id: string, outputs = new Map<string, unknown>()) => {
    const { data, isSample } = sourcesFor({ nodes, edges }, kinds, id, outputs).find(({ key }) => key === "n2")!;
    return [Object.keys(data as object).toString(), isSample];
  };
  assert.deepEqual(
    [read("n3"), read("n4"), read("n5")],
    [
      ["status", true],
      ["status,message", true],
      ["status", true],
    ]
  );
  const worked = new Map([["n2", { status: 200, body: {} }]]);
  assert.deepEqual(
    [read("n3", worked), read("n4", worked)],
    [
      ["status,body", false],
      ["status,message", true],
    ]
  );
});
