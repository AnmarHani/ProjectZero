// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { completeMapping, isRequiredStatus, moveStatus } from "./status-order";
import type { TStatus, TStatusPreview } from "./status-set.service";

const status = (id: string, group: TStatus["group"]): TStatus => ({
  id,
  group,
  label: id,
  name: { en: id, ar: "" },
  color: "#111111",
  default: false,
  items: 0,
});

test("reordering stays in the group and preserves all other positions", () => {
  const rows = [status("a", "blocked"), status("b", "unstarted"), status("c", "blocked"), status("d", "blocked")];
  assert.deepEqual(moveStatus(rows, "d", "a", "before"), ["d", "b", "a", "c"]);
  assert.deepEqual(moveStatus(rows, "a", "c", "after"), ["c", "b", "a", "d"]);
  assert.equal(moveStatus(rows, "a", "c", "before"), undefined);
  assert.equal(moveStatus(rows, "a", "b", "after"), undefined);
  assert.equal(moveStatus(rows, "a", "a", "after"), undefined);
  assert.equal(moveStatus(rows, "x", "a", "after"), undefined);
});

test("Todo and Done each keep one status", () => {
  const todo = status("todo", "unstarted");
  const done = status("done", "completed");
  const blocked = status("blocked", "blocked");
  const rows = [todo, done, blocked];
  assert.equal(isRequiredStatus(todo, rows), true);
  assert.equal(isRequiredStatus(done, rows), true);
  assert.equal(isRequiredStatus(blocked, rows), false);
  assert.equal(isRequiredStatus(todo, [...rows, status("ready", "unstarted")]), false);
});

test("mapping includes every old status and keeps the destinations in the fresh preview", () => {
  const preview: TStatusPreview = {
    token: "old",
    map: [
      { from: status("old-todo", "unstarted"), to: status("todo", "unstarted"), items: 3 },
      { from: status("old-blocked", "blocked"), to: null, items: 0 },
    ],
  };
  assert.equal(completeMapping(preview, {}), undefined);
  assert.deepEqual(completeMapping(preview, { "old-todo": "other", "old-blocked": "todo" }), {
    "old-todo": "todo",
    "old-blocked": "todo",
  });
  const revised = { token: "new", map: [{ from: preview.map[0].from, to: status("ready", "unstarted"), items: 4 }] };
  assert.deepEqual(completeMapping(revised, {}), { "old-todo": "ready" });
});
