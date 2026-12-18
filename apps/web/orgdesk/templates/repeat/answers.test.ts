// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TVariable } from "../../services/template.service";
import { answersOf, payloadOf } from "./answers";

const variables: TVariable[] = [
  { key: "employee", type: "text", name: { en: "Employee" }, default: "Maya" },
  { key: "first_day", type: "date", name: { en: "First day" }, default: { rule: "START" } },
  { key: "owner", type: "person", name: { en: "Owner" }, default: { role: "creator" } },
];

test("a new schedule starts with what the template gives, and no rule", () => {
  assert.deepEqual(answersOf(variables, null, "me"), { values: { employee: "Maya", owner: "me" }, rules: {} });
});

test("a schedule's own answers come back as values and rules", () => {
  const given = { employee: { value: "Omar" }, first_day: { rule: "START + 2 weeks" } };
  assert.deepEqual(answersOf(variables, given, "me"), {
    values: { employee: "Omar" },
    rules: { first_day: "START + 2 weeks" },
  });
});

test("only a date is sent as a rule, and an empty answer is not sent", () => {
  const answers = {
    values: { employee: "", owner: "me" },
    rules: { first_day: "  START + 1 week ", employee: "START" },
  };
  assert.deepEqual(payloadOf(variables, answers), {
    owner: { value: "me" },
    first_day: { rule: "START + 1 week" },
  });
});

test("an empty rule leaves the date to the template", () => {
  assert.deepEqual(payloadOf(variables, { values: {}, rules: { first_day: " " } }), {});
});
