// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TField, TFieldType, TFieldValue } from "@/projectzero/fields/types";
import { changedValues, currentValues, startValues } from "./defaults";

const name = { en: "", ar: "", label: "" };
const options = ["a", "b", "old"].map((id) => ({ id, label: name, color: "", archived: id === "old" }));

const field = (id: string, type: TFieldType, value: TFieldValue = null): TField => ({
  id,
  key: `customproperty_${id}`,
  type,
  scope: { kind: "organization", id: null },
  name,
  help: name,
  required: false,
  default: value,
  config: {},
  options,
  view_roles: [],
  edit_roles: [],
  can_edit: true,
  hidden_at: null,
  purge_at: null,
});

test("a new item starts with the default of every type", () => {
  const defaults: [TFieldType, TFieldValue][] = [
    ["text", "Cairo"],
    ["long_text", "One\nTwo"],
    ["number", "1850"],
    ["money", "1850.50"],
    ["date", "2026-12-20"],
    ["datetime", "2026-12-20T09:00:00Z"],
    ["dropdown", "b"],
    ["labels", ["a", "b"]],
    ["person", "7b1d"],
    ["checkbox", false],
    ["rating", 4],
    ["progress", 0],
    ["link", "https://example.com"],
  ];
  const fields = defaults.map(([type, value]) => field(type, type, value));
  assert.deepEqual(startValues(fields), Object.fromEntries(defaults));
  assert.deepEqual(startValues([field("empty", "text")]), { empty: null });
});

test("what the server would refuse is not a start value", () => {
  const fields = [
    field("dropdown", "dropdown", "old"),
    field("labels", "labels", ["old", "a", "gone"]),
    field("file", "file"),
    field("relation", "relation", "only its ID"),
  ];
  assert.deepEqual(startValues(fields), { dropdown: null, labels: ["a"], file: null, relation: null });
});

test("a copy starts with the values of its original and not with the defaults", () => {
  const fields = [
    field("text", "text", "Cairo"),
    field("number", "number", "5"),
    field("file", "file"),
    field("open", "relation"),
    field("closed", "relation"),
  ];
  const open = { id: "i", ref: "TK-1", name: "One", project_id: "p" };
  const copied = { text: "Giza", file: { id: "f", name: "a.pdf", size: 1 }, open, closed: { private: true } as const };
  assert.deepEqual(startValues(fields, copied), { text: "Giza", number: null, file: null, open, closed: null });
});

test("a change of the project keeps the fields of the organization and drops those of the project", () => {
  const everywhere = [field("city", "text", "Cairo"), field("cost", "number", "5")];
  const given = { city: "Giza", of_first: "x" };
  const inProject = (id: string, value: TFieldValue) => {
    const fields = [...everywhere, field(id, "text", value)];
    return currentValues(fields, startValues(fields), given);
  };
  assert.deepEqual(inProject("of_first", null), { city: "Giza", cost: "5", of_first: "x" });
  assert.deepEqual(inProject("of_second", "y"), { city: "Giza", cost: "5", of_second: "y" });
  assert.deepEqual(currentValues([], {}, given), {});
});

test("a default that was emptied stays empty", () => {
  const fields = [field("city", "text", "Cairo")];
  assert.deepEqual(currentValues(fields, startValues(fields), { city: null }), { city: null });
});

test("only what the item does not have yet is saved", () => {
  const values = { same: "1", labels: ["a"], empty: "", none: null, emptied: null, added: 3, unticked: false };
  const saved = { same: "1", labels: ["a"], emptied: "x" };
  assert.deepEqual(changedValues(values, saved), { emptied: null, added: 3, unticked: false });
  assert.deepEqual(changedValues(values), { same: "1", labels: ["a"], added: 3, unticked: false });
});
