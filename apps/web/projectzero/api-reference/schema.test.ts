// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { SAMPLE, sampleOf } from "./tests/sample";
import { answerExample, bodyExample, fieldsOf, kindOf, PLACEHOLDER, resolved, rowOf } from "./schema";

const shapes = SAMPLE.components.schemas;
const page = sampleOf("get_work_items").answers[0].schema!;
const made = sampleOf("post_work_items");

test("fields say what they are, the required ones first", () => {
  const fields = fieldsOf(made.body!.schema, shapes);
  assert.deepEqual(
    fields.map(({ name, isRequired, canBeNull, value }) => [name, isRequired, canBeNull, kindOf(value)]),
    [
      ["name", true, false, "string"],
      ["state_id", false, true, "uuid"],
      ["priority", false, false, "option"],
    ]
  );
});

test("what is named elsewhere is looked up, also in a list and where it can be null", () => {
  const fields = Object.fromEntries(fieldsOf(shapes.Task, shapes).map((field) => [field.name, field]));
  assert.deepEqual([fields.parent.canBeNull, fields.parent.hasFields], [true, true]);
  assert.deepEqual([fields.people.isList, fields.people.hasFields], [true, true]);
  assert.deepEqual(
    fieldsOf(fields.people.value, shapes).map(({ name }) => name),
    ["id", "display_name"]
  );
  assert.deepEqual(
    fieldsOf(fields.values.value, shapes).map(({ name }) => name),
    ["<key>"]
  );
  assert.equal(resolved({ $ref: "#/components/schemas/Nothing" }, shapes).schema.type, undefined);
});

test("an answer in pages shows one row", () => {
  assert.equal(resolved(rowOf(page, shapes)!, shapes).name, "Task");
  assert.equal(rowOf(shapes.Task, shapes), undefined);
  const { results, next_cursor: next } = answerExample(page, shapes) as { results: object[]; next_cursor: null };
  assert.equal(results.length, 1);
  assert.equal(next, null);
});

test("an answer repeats what the body says, but never a place that is to be filled in", () => {
  const {
    id,
    state_id: state,
    ...said
  } = answerExample(shapes.Task, shapes, made.body!.example) as Record<string, unknown>;
  for (const each of [id, state]) assert.match(String(each), /^[\da-f]{8}(-[\da-f]{4}){3}-[\da-f]{12}$/);
  assert.notEqual(id, state);
  assert.deepEqual(said, {
    name: "Order laptops",
    priority: "high",
    parent: { id, display_name: "Sara" },
    people: [{ id, display_name: "Sara" }],
    values: { "<key>": 1.5 },
  });
  const other = answerExample(shapes.Task, shapes, { name: 5 }) as { name: string };
  assert.equal(typeof other.name, "string");
});

test("a body without an example has only what is required, with a place for each ID", () => {
  const schema = {
    type: "object",
    properties: {
      ids: { type: "array", items: { type: "string", format: "uuid" } },
      starts_at: { type: "string" },
      kind: { type: "string", enum: ["project", "list"] },
      note: { type: "string" },
    },
    required: ["ids", "starts_at", "kind"],
  };
  const example = bodyExample(schema, shapes);
  assert.deepEqual(example, { ids: ["<ID>"], starts_at: "2026-05-31T09:30:00Z", kind: "project" });
  assert.match(JSON.stringify(example), PLACEHOLDER);
  const both = { type: "object", properties: { en: { type: "string" }, ar: { type: "string" } } };
  const optional = { type: "object", properties: { label: both, color: { type: "string" } } };
  assert.deepEqual(bodyExample(optional, shapes), { label: { en: "text", ar: "text" } });
  assert.doesNotMatch("<p>Three</p><h2>Hi</h2>", PLACEHOLDER);
});
