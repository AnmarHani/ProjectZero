/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { mock, test } from "node:test";
import { assignAfterCreate, selectedType, typeInput, withSavedType } from "./selection";

const selection = { projectId: "design", typeId: "review" };
const created = { projectId: "design", issueId: "new-item" };

test("the ordinary task and a change of project both leave the picker empty", () => {
  assert.equal(selectedType(null, "design"), null);
  assert.equal(selectedType(selection, "design"), "review");
  assert.equal(selectedType(selection, "engineering"), null);
});

test("only an explicit choice from the item's project triggers an assignment after creation", async () => {
  const assign = mock.fn(async (_project: string, _issue: string, _type: string) => {});
  assert.equal(await assignAfterCreate(null, created, assign), "skipped");
  assert.equal(await assignAfterCreate(selection, { ...created, projectId: "engineering" }, assign), "skipped");
  assert.equal(await assignAfterCreate(selection, { ...created, isDraft: true }, assign), "skipped");
  assert.equal(await assignAfterCreate(selection, created, assign), "saved");
  assert.deepEqual(
    assign.mock.calls.map((call) => call.arguments),
    [["design", "new-item", "review"]]
  );
});

test("a refused assignment reports failure without throwing back into work item creation or retrying", async () => {
  const assign = mock.fn(async () => {
    throw new Error("refused");
  });
  assert.equal(await assignAfterCreate(selection, created, assign), "failed");
  assert.equal(assign.mock.callCount(), 1);
});

test("names are trimmed and either language suffices, including for milestones", () => {
  const blank = { name_en: "  ", name_ar: "\t", is_milestone: false, color: "#112233" };
  assert.equal(typeInput(blank), null);
  assert.deepEqual(typeInput({ ...blank, name_en: " Review " }), {
    name_en: "Review",
    name_ar: "",
    is_milestone: false,
    color: "#112233",
  });
  assert.deepEqual(typeInput({ ...blank, name_ar: " تسليم ", is_milestone: true }), {
    name_en: "",
    name_ar: "تسليم",
    is_milestone: true,
    color: "#112233",
  });
});

test("creating makes the type available and editing replaces its labels without changing the selected ID", () => {
  const review = { id: "review", name_en: "Review", name_ar: "", is_milestone: false, color: "", is_active: true };
  const list = withSavedType({ results: [], can_manage: true }, review);
  assert.deepEqual(list.results, [review]);
  const edited = { ...review, name_en: "Design review", name_ar: "مراجعة التصميم", is_milestone: true };
  const updated = withSavedType(list, edited);
  assert.deepEqual(updated.results, [edited]);
  assert.equal(updated.results[0].id, selectedType(selection, "design"));
  assert.equal(updated.can_manage, true);
  assert.deepEqual(list.results, [review]);
});
