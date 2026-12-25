// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPortalTypeDetail } from "../services/portal.service";
import type { TAction } from "./ask";
import { changeField, isChecked, rowsOf, selection, stepsOf, toggle, toggleAll, withResults } from "./confirm";

const title = { en: "Laptop", ar: "حاسوب" };
const type: TPortalTypeDetail = {
  id: "device",
  name: { ...title, label: title.en },
  icon: { in_use: "icon" },
  version: 1,
  department: { id: "it", code: "IT", name: { en: "IT", ar: "التقنية", label: "IT" } },
  for_you: true,
  for_others: false,
  steps: [],
  readers: { groups: [], admins_can_read: false },
  form: {
    sections: [
      {
        key: "a",
        title,
        questions: [
          { field_id: "reason", type: "text", required: true, options: [], label: title, help: title },
          { field_id: "accept", type: "checkbox", required: true, options: [], label: title, help: title },
        ],
      },
    ],
  },
  help_links: [],
};
const draft: TAction = {
  kind: "request.draft",
  n: 1,
  signed: "draft",
  checked: true,
  can_run: true,
  why_not: null,
  request_type: type,
  fields: { type_id: type.id, title: "Laptop", answers: { accept: true } },
  needs: [],
  after: [],
  before: {},
  readers: null,
  marks: [],
  thing: null,
  from: null,
};
const send: TAction = {
  ...draft,
  request_type: undefined,
  kind: "request.send",
  n: 2,
  signed: "send",
  checked: false,
  can_run: false,
  why_not: "answers_missing",
  fields: { draft: 1 },
  after: [1],
  missing_answers: ["reason"],
};

test("Send unlocks after editing all required answers, without opting in automatically", () => {
  let rows = rowsOf([draft, send]);
  assert.equal(selection(rows).state, "some");
  assert.deepEqual(stepsOf(toggle(rows, 2, true)), [{ signed: "draft", fields: {}, anyway: false }]);
  rows = changeField(rows, 1, "answers", { accept: true, reason: "Travel" });
  assert.equal(isChecked(rows[1]), false);
  assert.equal(rows[1].action.can_run, true);
  rows = toggleAll(rows);
  assert.deepEqual(stepsOf(rows), [
    { signed: "draft", fields: { answers: { accept: true, reason: "Travel" } }, anyway: false },
    { signed: "send", fields: {}, anyway: false },
  ]);
  assert.equal(selection(rows).state, "all");
  assert.equal(selection(toggle(rows, 1, false)).state, "none");
  for (const answers of [
    { accept: false, reason: "Travel" },
    { accept: true, reason: "   " },
  ]) {
    assert.equal(isChecked(changeField(rows, 1, "answers", answers)[1]), false);
  }
  assert.equal(isChecked(changeField(rows, 1, "title", "")[1]), false);
});

test("editing answers cannot undo a rights refusal", () => {
  const rows = rowsOf([draft, { ...send, why_not: "forbidden" }]);
  assert.equal(changeField(rows, 1, "answers", { accept: true, reason: "Travel" })[1].action.can_run, false);
});

test("a changed form or reader list blocks send retries, even with complete answers", () => {
  const rows = toggleAll(changeField(rowsOf([draft, send]), 1, "answers", { reason: "Travel", accept: true }));
  const failed = withResults(rows, [
    { n: 1, state: "failed", code: "request_changed", fields: [], thing: null, message: "", now: {} },
    { n: 2, state: "needs_step", code: null, fields: [], thing: null, message: "", now: {} },
  ]);
  assert.deepEqual(stepsOf(toggleAll(failed)), []);
});
