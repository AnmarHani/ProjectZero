/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import {
  deleteAdvancedFilter,
  getAdvancedFilter,
  hasAdvancedChanges,
  setAdvancedExpression,
  updateAdvancedView,
  upsertAdvancedFilter,
} from "./advanced-state";

const expression = { or: [{ priority__exact: "low" }, { priority__exact: "high" }] };
const entry = {
  expression,
  initialExpression: {},
  workspaceSlug: "org",
  areFieldsReady: true,
  canClear: true,
  canSaveView: true,
  canUpdateView: true,
};

test("Updating an advanced view never replaces hidden conditions with the visible subset", async (t) => {
  const id = "hidden";
  t.after(() => deleteAdvancedFilter(id));
  let calls = 0;
  upsertAdvancedFilter(id, {
    ...entry,
    expression: { or: [{ customproperty_42__exact: "secret" }, { priority__exact: "low" }] },
    updateView: () => {
      calls++;
    },
  });
  await assert.rejects(updateAdvancedView(id));
  assert.equal(calls, 0);
  assert.ok(hasAdvancedChanges(getAdvancedFilter(id)!));
});

test("Rejected updates keep the advanced draft available for retry", async (t) => {
  const id = "failed";
  t.after(() => deleteAdvancedFilter(id));
  upsertAdvancedFilter(id, { ...entry, updateView: () => Promise.reject(new Error("Save failed")) });
  await assert.rejects(updateAdvancedView(id), /Save failed/);
  assert.ok(hasAdvancedChanges(getAdvancedFilter(id)!));
});

test("Only the submitted expression becomes the baseline when a save completes", async (t) => {
  const id = "success";
  t.after(() => deleteAdvancedFilter(id));
  upsertAdvancedFilter(id, {
    ...entry,
    updateView: async (sent) => {
      assert.deepEqual(sent, expression);
      setAdvancedExpression(id, { priority__exact: "medium" });
    },
  });
  await updateAdvancedView(id);
  const saved = getAdvancedFilter(id)!;
  assert.deepEqual(saved.initialExpression, expression);
  assert.ok(hasAdvancedChanges(saved));
});

test("An accepted update clears the draft flag after the request completes", async (t) => {
  const id = "pending";
  t.after(() => deleteAdvancedFilter(id));
  let accept!: () => void;
  const pending = new Promise<void>((resolve) => {
    accept = resolve;
  });
  upsertAdvancedFilter(id, { ...entry, updateView: () => pending });
  const saving = updateAdvancedView(id);
  assert.ok(hasAdvancedChanges(getAdvancedFilter(id)!));
  accept();
  await saving;
  assert.equal(hasAdvancedChanges(getAdvancedFilter(id)!), false);
});
