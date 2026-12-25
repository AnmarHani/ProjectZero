// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { changeType, copyItem, insertAfter, moveItem, newItem, pasteOptions, removeItem, withoutEmpty } from "./edit";
import type { TDefinition, TItem } from "./types";

const colours = [
  { id: "blue1", label: "Blue" },
  { id: "gold1", label: "Gold" },
];
const choice = (): TItem => ({
  ...newItem("choice"),
  title: "Which colour?",
  help: "One is enough.",
  required: true,
  options: colours,
  right: ["gold1"],
});

test("another type keeps the texts, the options and what was right", () => {
  const first = choice();
  const many = changeType(first, "choices");
  assert.deepEqual(
    [many.title, many.help, many.required, many.options, many.right],
    [first.title, first.help, true, colours, ["gold1"]]
  );
  assert.equal(many.id, first.id);
  assert.deepEqual(changeType(first, "table").rows, colours);
});

test("a look at a type without options and back loses nothing", () => {
  const first = choice();
  const text = changeType(first, "short_text", { choice: first });
  assert.equal(text.options, undefined);
  assert.equal(text.right, null);
  const back = changeType(text, "choice", { choice: first, short_text: text });
  assert.deepEqual(back, first);
});

test("a question goes with what rules ask about it", () => {
  const first = choice();
  const about = { question: first.id, op: "answered" as const, value: null };
  const second = { ...newItem("yes_no"), show_if: { match: "all" as const, conditions: [about] } };
  const third = {
    ...newItem("yes_no"),
    show_if: { match: "any" as const, conditions: [about, { ...about, question: second.id }] },
  };
  const left = removeItem([first, second, third], first.id);
  assert.equal(left[0].show_if, null);
  assert.deepEqual(
    left[1].show_if?.conditions.map(({ question }) => question),
    [second.id]
  );
});

test("a copy ends the form by its own answer", () => {
  const first = choice();
  first.end_if = { match: "all", conditions: [{ question: first.id, op: "is", value: ["blue1"] }] };
  const copy = copyItem(first);
  assert.notEqual(copy.id, first.id);
  assert.equal(copy.end_if?.conditions[0].question, copy.id);
});

test("questions are put in and moved", () => {
  const [a, b, c] = [newItem("date"), newItem("time"), newItem("stars")];
  assert.deepEqual(insertAfter([a, b], a.id, c), [a, c, b]);
  assert.deepEqual(insertAfter([a, b], null, c), [a, b, c]);
  assert.deepEqual(moveItem([a, b, c], 0, 2), [b, c, a]);
  assert.deepEqual(moveItem([a, b, c], 2, 3), [a, b, c]);
});

test("a pasted list becomes options", () => {
  const list = [{ id: "one1", label: "" }, ...colours];
  const next = pasteOptions(list, 0, "- Red\n\n- Green\r\n3) White", 5);
  assert.deepEqual(
    next?.map(({ label }) => label),
    ["Red", "Green", "White", "Blue", "Gold"]
  );
  assert.equal(pasteOptions(list, 0, "one line", 5), null);
});

test("lines without a text are left out, if enough are left and no rule needs them", () => {
  const first = { ...choice(), options: [...colours, { id: "none1", label: "" }, { id: "none2", label: " " }] };
  const second = { ...newItem("stars"), show_if: null };
  const form = { items: [first, second] } as unknown as TDefinition;
  assert.deepEqual(withoutEmpty(form).items[0].options, colours);
  assert.equal(withoutEmpty(form).items[1], second);
  const fresh = { items: [newItem("choice")] } as unknown as TDefinition;
  assert.equal(withoutEmpty(fresh), fresh);
  const rule = { match: "all" as const, conditions: [{ question: first.id, op: "is" as const, value: ["none1"] }] };
  const asked = { items: [first, { ...second, show_if: rule }] } as unknown as TDefinition;
  assert.deepEqual(
    withoutEmpty(asked).items[0].options?.map(({ id }) => id),
    [...colours.map(({ id }) => id), "none1"]
  );
});
