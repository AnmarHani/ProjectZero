// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPayload, TVariable } from "../services/template.service";
import { dateRuleOf, filled, problemOf, questionOf, startValues, usesStart } from "./variables";

const variable = (one: Partial<TVariable>): TVariable => ({ key: "v", type: "text", name: { en: "V" }, ...one });
const payload = (one: Partial<TPayload>): TPayload => ({ format: 1, kind: "work_item", variables: [], ...one });

test("the start date is asked for only when a date is counted from it", () => {
  assert.equal(usesStart(payload({ items: [{ n: 1, title: "A", due: "TODAY + 3" }] })), false);
  assert.equal(usesStart(payload({ items: [{ n: 1, title: "A", due: "START + 3" }] })), true);
  assert.equal(usesStart(payload({ items: [{ n: 1, title: "Starting soon" }] })), false);
  assert.equal(usesStart(payload({ variables: [variable({ type: "date", default: { rule: "START" } })] })), true);
});

test("a person starts with the one using the template where it says so, and a date waits for its rule", () => {
  const values = startValues(
    [
      variable({ key: "who", type: "person", default: { role: "creator" } }),
      variable({ key: "when", type: "date", default: { rule: "START + 1" } }),
      variable({ key: "laptop", type: "yes_no", default: true }),
      variable({ key: "office", type: "choice", default: "riyadh" }),
      variable({ key: "empty", type: "text" }),
    ],
    "me"
  );
  assert.deepEqual(values, { who: "me", laptop: true, office: "riyadh" });
  assert.equal(dateRuleOf(variable({ type: "date", default: { rule: "START + 1" } })), "START + 1");
  assert.equal(dateRuleOf(variable({ type: "text", default: "START" })), null);
});

const name = (key: string) => key.toUpperCase();

test("a variable is asked with the input of its kind", () => {
  assert.equal(questionOf(variable({ type: "yes_no" }), name).type, "checkbox");
  assert.equal(questionOf(variable({ type: "choice", options_from: { field: "f" } }), name).type, "text");
  const priority = questionOf(variable({ type: "choice", options_from: "priority", required: true }), name);
  assert.equal(priority.type, "dropdown");
  assert.equal(priority.required, true);
  assert.deepEqual(priority.options[0], { id: "urgent", label: { en: "URGENT", ar: "URGENT" } });
  const money = questionOf(variable({ type: "money", currency: "SAR" }), name);
  assert.deepEqual(money.config, { currency: "SAR" });
});

test("empty answers are not sent, and a problem is found at its variable", () => {
  assert.deepEqual(filled({ a: "", b: null, c: 0, d: false, e: "x" }), { c: 0, d: false, e: "x" });
  const problems = [{ at: "var:who", code: "required", message: "Who is needed." }];
  assert.equal(problemOf(problems, "who"), "Who is needed.");
  assert.equal(problemOf(problems, "when"), undefined);
});
