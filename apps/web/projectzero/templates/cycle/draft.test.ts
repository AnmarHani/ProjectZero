// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { anchorsOf } from "../dates/anchors";
import { addItem, changeItem, emptyDraft, itemsOf, withCycleRow } from "../draft";

test("one cycle in a blank draft with a relative fortnight, without altering saved dates or numbers", () => {
  const blank = withCycleRow({ ...emptyDraft("cycle"), cycles: [] });
  assert.deepEqual(blank.cycles, [{ n: 1, name: "", start: "START", end: "{{cycle1.start}} + 13 days" }]);
  const captured = { ...blank, cycles: [{ n: 7, name: "Launch", start: null, end: "TODAY" }] };
  assert.equal(withCycleRow(captured), captured);
  assert.deepEqual(anchorsOf(captured).slice(-2), [
    { value: "{{cycle7.start}}", part: "cycle_start", name: "Launch" },
    { value: "{{cycle7.end}}", part: "cycle_end", name: "Launch" },
  ]);
});

test("new work items and sub-items join the cycle, and each can be removed independently", () => {
  const draft = { ...emptyDraft("cycle"), cycles: [{ n: 9, name: "Release" }] };
  const { doc, n } = addItem(draft, null);
  const child = addItem(doc, n);
  assert.deepEqual(
    itemsOf(child.doc).map((item) => item.cycle),
    [9, 9]
  );
  const removed = changeItem(child.doc, n, { cycle: undefined });
  assert.deepEqual(
    itemsOf(removed).map((item) => item.cycle),
    [undefined, 9]
  );
  assert.equal(itemsOf(addItem({ ...draft, kind: "project" }, null).doc)[0].cycle, undefined);
  assert.deepEqual(withCycleRow(emptyDraft("work_item")).cycles, []);
});
