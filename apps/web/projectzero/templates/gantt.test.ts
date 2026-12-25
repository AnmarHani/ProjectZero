// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { ganttRows } from "./gantt";

const items = [
  { n: 1, title: "Brief", modules: [1], start: "2028-02-28", due: "2028-02-29" },
  { n: 2, title: "Launch", modules: [2], start: "2028-03-01", due: "2028-03-01" },
  { n: 3, title: "Later", modules: [2], start: null, due: null },
];
const link = { from: 1, to: 2, type: "FS" as const, lag_days: 0 };
test("dates in a four-day plan have room for labels and stay inside the chart", () => {
  const { ticks, width } = ganttRows([{ ...items[0], due: "2028-03-02" }], [], null);
  assert.equal(ticks.length, 2);
  assert(ticks[1].x - ticks[0].x >= 90);
  assert(ticks[1].x + 85 <= width);
});
test("an inclusive leap-day bar ends at the next start and the blocker connects them", () => {
  const { bars, connectors, ticks } = ganttRows(items, [link], null);
  assert.equal(ticks.length, 3);
  assert.equal(bars[0].bar?.right, bars[1].bar?.left);
  assert.equal(bars[2].bar, null);
  assert.deepEqual(connectors, [{ from: 0, to: 1, start: bars[0].bar?.right, end: bars[1].bar?.left }]);
});
test("a module keeps its external predecessor reference without drawing to an absent row", () => {
  const { bars, connectors } = ganttRows(items, [link], 2);
  assert.deepEqual(
    bars.map((row) => row.item.n),
    [2, 3]
  );
  assert.deepEqual(bars[0].links, [link]);
  assert.deepEqual(connectors, []);
});
test("undated and inverted rows do not distort bounds, and century-long ranges stay bounded", () => {
  const invalid = { ...items[0], due: "2027-01-01" };
  assert.equal(ganttRows([items[2], invalid], [], null).ticks.length, 0);
  assert(ganttRows([{ ...items[1], due: "2228-01-01" }], [], null).ticks.length <= 17);
});

test("a cycle spans its own dates without stealing an item's dependencies, even when their numbers match", () => {
  const cycles = [{ n: 2, name: "Release", start: "2028-02-16", end: "2028-03-07" }];
  const { bars, connectors } = ganttRows(items, [link], null, cycles);
  assert(bars[0].isCycle && !bars[1].isCycle);
  assert.deepEqual(bars[0].links, []);
  assert(bars[0].bar!.left < bars[1].bar!.left);
  assert(bars[0].bar!.right > bars[2].bar!.right);
  assert.deepEqual(connectors, [{ from: 1, to: 2, start: bars[1].bar!.right, end: bars[2].bar!.left }]);
  assert.equal(ganttRows([], [], null, cycles).bars.length, 1);
});
