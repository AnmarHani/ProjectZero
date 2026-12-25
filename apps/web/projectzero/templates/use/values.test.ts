// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPlan, TPlannedItem, TVariable } from "../../services/template.service";
import {
  defaults,
  emptyInputs,
  missingAnswers,
  missingLabels,
  previewKey,
  restoreExamples,
  storeExamples,
  toBody,
} from "./values";

const variables: TVariable[] = [
  { key: "price", type: "money", name: { en: "Budget" }, currency: "SAR", default: "123.40" },
  { key: "buddy", type: "person", name: { en: "Buddy", ar: "المرافق" } },
  { key: "day", type: "date", name: { en: "Day" } },
  { key: "review", type: "yes_no", name: { en: "Review" }, default: false },
  { key: "who", type: "person", name: { en: "Who" }, default: { role: "creator" } },
];

test("a single use sends only the current questions and preserves exact money and an explicit no", () => {
  assert.deepEqual(defaults(variables, "me"), { price: "123.40", review: false, who: "me" });
  assert.deepEqual(toBody(variables, { price: "123.40", buddy: " ", day: null, review: false, deleted: "gone" }), {
    price: "123.40",
    review: false,
  });
});

test("preview examples stay with one person and template, and only restore compatible variables", () => {
  assert.notEqual(previewKey("a", "t"), previewKey("b", "t"));
  assert.notEqual(previewKey("a", "t"), previewKey("a", "other"));
  const saved = storeExamples(variables, { price: "123.00", review: false, deleted: "unused" });
  assert.deepEqual(restoreExamples(variables, saved), { price: "123.00", review: false });
  assert.deepEqual(restoreExamples([{ ...variables[0], type: "text" }], saved), {});
  assert.deepEqual(restoreExamples(variables, "not JSON"), {});
});

test("only missing optional inputs explain an empty assignment or date", () => {
  const source = { n: 1, title: "Test", assignees: [{ var: "buddy" }], due: "{{ day }} + 1" };
  const row = { assignees: [], start: null, due: null } as unknown as TPlannedItem;
  const empty = missingAnswers(variables, {});
  assert.deepEqual(emptyInputs(row, source, empty), { person: variables[1], date: variables[2] });
  assert.deepEqual(emptyInputs(row, source, missingAnswers(variables, { buddy: "x", day: "2027-06-01" })), {
    person: undefined,
    date: undefined,
  });
  assert.equal(emptyInputs(row, { ...source, assignees: [{ var: "who" }] }, empty).person, undefined);
});

test("the count of missing labels excludes teams and duplicates before and after choosing to add them", () => {
  const plan = {
    left_out: [
      { at: "item:1.labels", what: "Red" },
      { at: "item:2.labels", what: "red" },
      { at: "item:2.team", what: "Design" },
    ],
    items: [],
  } as unknown as TPlan;
  assert.equal(missingLabels(plan), 1);
  assert.equal(
    missingLabels({
      ...plan,
      left_out: [],
      items: [
        {
          labels: [
            { name: "Red", create: true },
            { name: "Blue", create: false },
          ],
        } as TPlannedItem,
      ],
    }),
    1
  );
});
