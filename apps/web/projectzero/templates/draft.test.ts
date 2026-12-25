// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPayload } from "../services/template.service";
import {
  addItem,
  addVariable,
  emptyDraft,
  itemsOf,
  indent,
  keyFor,
  move,
  outdent,
  outline,
  problemsBy,
  removeItem,
  removeVariable,
  changeItem,
  usesOf,
} from "./draft";

const numbersOf = (doc: TPayload) => outline(doc.items as never).map(({ item, depth }) => `${item.n}@${depth}`);

const three = (): TPayload => {
  let doc = emptyDraft("work_item");
  for (const _ of [1, 2, 3]) doc = addItem(doc, null).doc;
  return doc;
};

test("work items move in and out, up and down, with their sub-items", () => {
  let doc = three();
  doc = indent(doc, 2);
  doc = indent(doc, 3);
  assert.deepEqual(numbersOf(doc), ["1@0", "2@1", "3@1"]);
  // The first of a level has nothing above it to go under.
  assert.equal(indent(doc, 1), doc);
  doc = indent(doc, 3);
  assert.deepEqual(numbersOf(doc), ["1@0", "2@1", "3@2"]);
  doc = outdent(doc, 2);
  assert.deepEqual(numbersOf(doc), ["1@0", "2@0", "3@1"]);
  doc = move(doc, 2, -1);
  assert.deepEqual(numbersOf(doc), ["2@0", "3@1", "1@0"]);
  doc = addItem(doc, 3).doc;
  doc = {
    ...doc,
    links: [
      { from: 4, to: 1, type: "FS" },
      { from: 2, to: 1, type: "FS" },
    ],
  };
  doc = removeItem(doc, 3);
  assert.deepEqual(numbersOf(doc), ["2@0", "1@0"]);
  assert.deepEqual(doc.links, [{ from: 2, to: 1, type: "FS" }]);
  // A new work item never takes the number of one that was deleted, since rules name items by number.
  assert.equal(addItem(doc, null).n, 5);
});

test("a variable is in use wherever a text, a rule or a value names it", () => {
  let doc = three();
  doc = addVariable(doc, "date").doc;
  doc = {
    ...doc,
    variables: [
      { ...doc.variables[0], key: "first_day" },
      { key: "boss", type: "person", name: {} },
    ],
  };
  const items = doc.items as Record<string, unknown>[];
  items[0].due = "{{first_day}} - 5 working days";
  items[1].assignees = [{ var: "boss" }];
  items[2].title = "Call {{ first_day_x }}";
  assert.deepEqual(usesOf(doc, "first_day"), [{ kind: "item", n: 1 }]);
  assert.deepEqual(usesOf(doc, "boss"), [{ kind: "item", n: 2 }]);
  assert.equal(removeVariable(doc, "boss"), doc);
  assert.equal(keyFor("First day!", []), "first_day");
  assert.equal(keyFor("يوم", ["value"]), "value_2");
  assert.equal(keyFor("2nd call", []), "v_2nd_call");
});

test("a problem of publishing is shown at its work item or variable", () => {
  const doc = { ...three(), variables: [{ key: "boss", type: "person" as const, name: {} }] };
  const found = problemsBy(doc, [
    { at: "items.1.title", code: "needs_text", message: "A title is needed." },
    { at: "variables.0.name", code: "needs_name", message: "A name is needed." },
    { at: "cycles", code: "one_cycle", message: "One cycle." },
  ]);
  assert.deepEqual([...found.items], [[2, ["A title is needed."]]]);
  assert.deepEqual([...found.variables], [["boss", ["A name is needed."]]]);
  assert.deepEqual(found.other, ["One cycle."]);
});

test("a subtree cannot be added or moved beyond five levels", () => {
  let doc = three();
  for (const n of [3, 4, 5, 6]) doc = addItem(doc, n).doc;
  assert.equal(addItem(doc, 7).doc, doc);
  assert.equal(indent(doc, 3), doc);
  const cleared = changeItem(doc, 3, { title: "" });
  assert.equal(itemsOf(cleared)[2].title, "");
  assert.equal(addItem(JSON.parse(JSON.stringify(removeItem(doc, 3))), null).n, 8);
});
