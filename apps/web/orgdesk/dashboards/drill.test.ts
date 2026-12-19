// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { drillExpectedCount, drillItemCode, drillQuery, drillRequestNumber } from "./drill";
import type { TPoint } from "./series";
import type { TCardResult, TDrillItem } from "./types";

const point = (overrides: Partial<TPoint> = {}): TPoint => ({
  key: "in_progress",
  name: "In progress",
  m0: 12,
  m1: null,
  combined: null,
  text: { m0: "12", m1: "", combined: "", empty: "3" },
  isOther: false,
  ...overrides,
});

const result: TCardResult = {
  computed_at: "2026-12-18T10:00:00Z",
  kind: "bar",
  measures: [{ label: "Count", fn: "count", unit: null }],
  combined: null,
  groups: [
    { key: "in_progress", label: "In progress", color: null, values: [12], combined: null, empty_count: 3 },
    { key: "open", label: "Open", color: null, values: [7], combined: null, empty_count: 1 },
  ],
  total: { values: [19], combined: null, empty_count: 4, count: 19 },
  truncated: false,
  scope_notice: true,
  ignored: [],
  error: null,
};

test("drillQuery carries visit filters, group key and empty flag", () => {
  assert.deepEqual(drillQuery(undefined, false, undefined), { filters: {} });
  assert.deepEqual(drillQuery(point(), false, { priority: "high" }), {
    filters: { priority: "high" },
    group: "in_progress",
  });
  assert.deepEqual(drillQuery(point(), true, {}), { filters: {}, group: "in_progress", empty: true });
  assert.deepEqual(drillQuery(undefined, true, {}), { filters: {}, empty: true });
  assert.deepEqual(drillQuery(point({ isOther: true, key: "other" }), false, {}), { filters: {} });
});

test("drillExpectedCount matches total, group count, and empty counts", () => {
  assert.equal(drillExpectedCount(result, undefined, false), 19);
  assert.equal(drillExpectedCount(result, point(), false), 12);
  assert.equal(drillExpectedCount(result, point(), true), 3);
  assert.equal(drillExpectedCount(result, undefined, true), 4);
  assert.equal(drillExpectedCount(undefined, point(), false), undefined);
});

test("drillItemCode and drillRequestNumber distinguish requests and work items", () => {
  const workItem: TDrillItem = {
    id: "1",
    name: "Fix layout",
    project_id: "p1",
    sequence_id: 42,
  };
  assert.equal(drillItemCode(workItem, "WEB"), "WEB-42");
  assert.equal(drillRequestNumber(workItem, "work_items"), undefined);

  const request: TDrillItem = {
    id: "2",
    name: "New laptop",
    project_id: "q1",
    od: { number: "IT-142" },
  };
  assert.equal(drillItemCode(request), "IT-142");
  assert.equal(drillRequestNumber(request, "requests"), "IT-142");
});
