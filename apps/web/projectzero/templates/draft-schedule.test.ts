// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPayload } from "../services/template.service";
import { changeItem, emptyDraft, itemsOf, move, removeItem } from "./draft";
import { scheduledAfter, scheduledDays, scheduleItem } from "./draft-schedule";
import { usesStart } from "./variables";

const draft = (): TPayload => ({
  ...emptyDraft("project"),
  items: [1, 2, 3, 4].map((n) => ({ n, title: "Task " + n, modules: [1] })),
});

function apply(doc: TPayload, n: number, after: number | null, days: string) {
  const result = scheduleItem(doc, n, after, days);
  assert.ok("doc" in result);
  return result.doc;
}

test("the start picker drives a branching chain of inclusive working days", () => {
  let doc = apply(draft(), 1, null, "1");
  assert.ok(usesStart(doc));
  doc = apply(doc, 2, 1, "3");
  doc = apply(doc, 3, 2, "٢");
  doc = apply(doc, 4, 1, "۱");
  assert.deepEqual(
    itemsOf(doc).map((item) => [item.start, item.due, scheduledDays(item), scheduledAfter(item, doc.links)]),
    [
      ['ONWORKDAY(START, "next")', "{{#1.start}}", 1, null],
      ["{{#1.due}} + 1 working day", "{{#2.start}} + 2 working days", 3, 1],
      ["{{#2.due}} + 1 working day", "{{#3.start}} + 1 working day", 2, 2],
      ["{{#1.due}} + 1 working day", "{{#4.start}}", 1, 1],
    ]
  );
  assert.deepEqual(doc.links, [
    { from: 1, to: 2, type: "FS", lag_days: 0 },
    { from: 2, to: 3, type: "FS", lag_days: 0 },
    { from: 1, to: 4, type: "FS", lag_days: 0 },
  ]);
  assert.deepEqual(scheduleItem(doc, 1, 3, "1"), { error: "loop" });
  assert.deepEqual(apply(doc, 2, 1, "٣"), doc);
  const moved = move(doc, 2, -1);
  assert.equal(itemsOf(moved)[0].start, "{{#1.due}} + 1 working day");
  assert.deepEqual(moved.links, doc.links);
});

test("a proposal leaves manual dates alone until applied and replaces only its own dependency", () => {
  const other = { from: 3, to: 4, type: "SS", lag_days: 5 };
  const before = changeItem({ ...draft(), links: [other] }, 1, { start: "TODAY", due: "2027-03-04" });
  const prepared = apply(before, 2, null, "2");
  const proposal = scheduleItem(prepared, 1, 2, "2");
  assert.ok("doc" in proposal);
  assert.equal(itemsOf(prepared)[0].start, "TODAY");
  assert.equal(itemsOf(prepared)[0].due, "2027-03-04");
  assert.deepEqual(prepared.links, [other]);
  const next = apply(proposal.doc, 3, null, "5");
  const changed = scheduleItem(next, 1, 3, "4");
  assert.ok("doc" in changed);
  assert.equal(changed.removed, 2);
  assert.deepEqual(changed.doc.links, [other, { from: 3, to: 1, type: "FS", lag_days: 0 }]);
  assert.deepEqual(itemsOf(changed.doc)[0].modules, [1]);
  assert.deepEqual(apply(changed.doc, 1, null, "4").links, [other]);
});

test("a missing task, missing date, invalid duration or incompatible relationship cannot be applied", () => {
  const doc = apply(draft(), 1, null, "1");
  for (const raw of ["", "-2", "0", "1.5", "1e3", "100001", "٢.٥"]) {
    assert.deepEqual(scheduleItem(doc, 2, 1, raw), { error: "days" });
  }
  assert.deepEqual(scheduleItem(doc, 1, 1, "1"), { error: "loop" });
  assert.deepEqual(scheduleItem(doc, 1, 9, "1"), { error: "missing" });
  assert.deepEqual(scheduleItem(doc, 1, 3, "1"), { error: "no_due" });
  for (const link of [
    { from: 1, to: 2, type: "FF" },
    { from: 1, to: 2, type: "FS", lag_days: 2 },
    { from: 2, to: 1, type: "relates_to" },
  ]) {
    assert.deepEqual(scheduleItem({ ...doc, links: [link] }, 2, 1, "3"), { error: "conflict" });
  }
});

test("reject loops through manual rules, cycle dates and existing blockers", () => {
  const doc = changeItem(draft(), 2, { due: "{{cycle1.end}}" });
  const cycles = [{ n: 1, name: "Launch", end: "{{#3.start}} + 5" }];
  assert.deepEqual(scheduleItem({ ...doc, cycles }, 3, 2, "1"), { error: "loop" });
  const other = changeItem(doc, 2, { due: "{{#3.due}} + 1" });
  assert.deepEqual(scheduleItem(other, 3, 2, "1"), { error: "loop" });
  const links = [
    { from: 3, to: 1, type: "FS" },
    { from: 1, to: 2, type: "FS" },
  ];
  assert.deepEqual(scheduleItem({ ...doc, links }, 3, 2, "1"), { error: "loop" });
});

test("deleting a predecessor clears shortcut dates without clearing a manual deadline", () => {
  let doc = apply(draft(), 1, null, "2");
  doc = apply(doc, 2, 1, "1");
  doc = apply(doc, 3, 1, "3");
  doc = changeItem(doc, 3, { due: "TODAY + 2 weeks" });
  const next = removeItem(doc, 1);
  assert.deepEqual(next.links, []);
  assert.equal(itemsOf(next)[0].start, undefined);
  assert.equal(itemsOf(next)[0].due, undefined);
  assert.equal(itemsOf(next)[1].start, undefined);
  assert.equal(itemsOf(next)[1].due, "TODAY + 2 weeks");
});
