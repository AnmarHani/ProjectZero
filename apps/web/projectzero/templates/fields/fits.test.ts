// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TField } from "../../fields/types";
import type { TPayload, TVariableType } from "../../services/template.service";
import { itemsOf, usesOf } from "../draft";
import { bind, bindingOf, fits, makeVariable } from "./fits";

test("every FIELD_FITS pair and every incompatible combination", () => {
  const pairs: Record<TVariableType, string[]> = {
    text: ["text", "link", "email", "phone"],
    long_text: ["long_text"],
    number: ["number", "rating", "progress"],
    money: ["money"],
    date: ["date", "datetime"],
    person: ["person"],
    choice: ["dropdown"],
    yes_no: ["checkbox"],
  };
  for (const type of Object.keys(pairs) as TVariableType[]) {
    for (const field of [...Object.values(pairs).flat(), "labels", "file", "formula", "relation"]) {
      assert.equal(fits(type, field as Parameters<typeof fits>[1]), pairs[type].includes(field), type + " → " + field);
    }
  }
  assert.ok(fits("money", "money", { field: "SAR", variable: "SAR" }));
  assert.ok(!fits("money", "money", { field: "SAR", variable: "USD" }));
  assert.ok(!fits("money", "money", { field: "SAR" }));
});

const initial: TPayload = {
  format: 1,
  kind: "work_item",
  variables: [],
  items: [{ n: 1, title: "Bug", fields: { keep: false, rating: 0 } }],
};
const field = {
  id: "f",
  name: { en: "Budget", ar: "الميزانية" },
  can_edit: true,
  required: true,
  type: "dropdown",
} as TField;

test("one edit creates and binds a required choice, without copying options", () => {
  const choice = makeVariable(initial, 1, field);
  assert.deepEqual(choice.variables, [
    { name: field.name, key: "budget", type: "choice", required: true, options_from: { field: "f" } },
  ]);
  assert.deepEqual(usesOf(choice, "budget"), [{ kind: "item", n: 1 }]);
  assert.deepEqual(itemsOf(choice)[0].fields, { keep: false, rating: 0, f: { var: "budget" } });
  assert.deepEqual(itemsOf(bind(choice, 1, "f")), initial.items);
  assert.deepEqual(bindingOf(false), { value: false });
  assert.deepEqual(bindingOf(0), { value: 0 });
  assert.deepEqual(bindingOf({ rule: "START + 1" }), { rule: "START + 1" });
  const money = makeVariable(choice, 1, { ...field, id: "cost", type: "money", config: { currency: "USD" } });
  assert.equal(money.variables[1].currency, "USD");
  assert.equal(money.variables[1].key, "budget_2");
});

test("readonly and calculated fields cannot generate variables", () => {
  assert.equal(makeVariable(initial, 1, { ...field, can_edit: false }), initial);
  assert.equal(makeVariable(initial, 1, { ...field, type: "formula" }), initial);
});
