// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import {
  box,
  connector,
  dayOf,
  extent,
  openingScale,
  scales,
  fitScale,
  iso,
  shift,
  spanOf,
  visibleNetwork,
  type Edge,
  type Network,
} from "./model";

const days = { start_date: "2028-02-28", target_date: "2028-03-01" };
const undated = { start_date: null, target_date: null };

test("calendar-day dragging preserves inclusive duration across leap days, DST and year boundaries", () => {
  assert.deepEqual(shift(days, "move", 2), { start_date: "2028-03-01", target_date: "2028-03-03" });
  assert.equal(iso(dayOf("2026-03-08") + 1), "2026-03-09");
  assert.equal(iso(dayOf("2026-01-01") - 1), "2025-12-31");
  assert.deepEqual(shift(days, "start", 10), { start_date: days.target_date, target_date: days.target_date });
  assert.deepEqual(shift(days, "end", -10), { start_date: days.start_date, target_date: days.start_date });
  assert.equal(shift(days, "start", 1).start_date, "2028-02-29");
  assert.equal(shift(days, "end", -1).target_date, "2028-02-29");
});
test("unplanned, single-date and invalid rows do not invent dates", () => {
  const due = { ...days, start_date: null };
  assert.deepEqual(shift(due, "move", -1), { start_date: null, target_date: "2028-02-29" });
  assert.deepEqual(shift(due, "start", -2), days);
  assert.deepEqual(shift(due, "start", 0), due);
  assert.deepEqual(shift(undated, "end", 1), undated);
  assert.equal(spanOf(undated), null);
  assert.equal(spanOf({ ...days, start_date: "2028-09-01" }), null);
  assert.equal(spanOf({ ...days, start_date: "bad" }), null);
});
test("fit excludes undated rows and keeps long plans inside the available chart width", () => {
  assert.deepEqual(extent([undated], 100), { start: 93, end: 107 });
  const span = extent([undated, days, { start_date: null, target_date: "2028-09-01" }], 0);
  assert.equal(span.start, dayOf(days.start_date));
  assert.equal(span.end, dayOf("2028-09-01"));
  const bar = box(span, span.start, fitScale(span, 240), 0);
  assert.equal(bar.end, 160);
  assert.equal(box({ start: 10, end: 12 }, 8, 40, 1).end, 200);
});
test("dependency paths touch the corresponding left or right edge even when time overlaps", () => {
  const a = { start: 30, end: 100, y: 26 };
  const b = { start: 50, end: 80, y: 78 };
  for (const type of ["FS", "SS", "FF", "SF"] as const) {
    const d = connector(a, b, type);
    assert.ok(d.startsWith(type[0] === "F" ? "M 100 26" : "M 30 26"));
    assert.ok(d.endsWith(type[1] === "F" ? "H 80" : "H 50"));
  }
  assert.match(connector(a, b, "FS"), /V 52/);
});
test("permissions are per item, with no editable rows in a completed cycle or hidden endpoints in the chart", () => {
  const edge: Edge = { from: "a", to: "b", type: "FS", delay: 0 };
  const hidden = { ...edge, from: null };
  const page: Network = { visible: ["a"], writable: ["a", "hidden"], edges: [edge] };
  const next: Network = { visible: ["b"], writable: [], edges: [edge, hidden, { ...edge, to: "outside" }] };
  assert.deepEqual(visibleNetwork([page], false).edges, []);
  const combined = visibleNetwork([page, next], false);
  assert.deepEqual([...combined.writable], ["a"]);
  assert.deepEqual(combined.edges, [edge, hidden]);
  assert.equal(visibleNetwork([page, next], true).writable.size, 0);
});

test("milestone markers follow visibility across batches without changing edit rights", () => {
  const unmarked: Network = { visible: ["ordinary"], writable: ["ordinary"], edges: [] };
  const marked = { visible: ["review"], writable: [], edges: [], milestones: ["review", "hidden"] };
  assert.equal(visibleNetwork([unmarked], false).milestones.size, 0);
  const plan = visibleNetwork([unmarked, marked], false);
  assert.deepEqual([...plan.milestones], ["review"]);
  assert.deepEqual([...plan.writable], ["ordinary"]);
  assert.deepEqual([...visibleNetwork([marked], true).milestones], ["review"]);
});

test("a timeline opens with everything in sight, as close as that allows", () => {
  assert.equal(openingScale({ start: 0, end: 6 }, 900), scales.week);
  assert.equal(openingScale({ start: 0, end: 5000 }, 900), Math.min(...Object.values(scales)));
  const half = openingScale({ start: 0, end: 40 }, 900);
  assert.ok(half < scales.week && half * 41 <= 900);
});
