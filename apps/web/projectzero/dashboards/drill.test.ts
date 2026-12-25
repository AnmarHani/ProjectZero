// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { approvalWaitMinutes, drillExpectedCount, drillItemCode, drillQuery, drillRequestNumber } from "./drill";
import type { TPoint } from "./series";
import type { TCardResult, TDrillItem } from "./types";

const point = (overrides: Partial<TPoint> = {}): TPoint => ({
  key: "in_progress",
  name: "In progress",
  short: "In progress",
  color: null,
  m0: 12,
  m1: null,
  combined: null,
  before: null,
  text: { m0: "12", m1: "", before: "", combined: "", empty: "3" },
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
    pz: { number: "IT-142" },
  };
  assert.equal(drillItemCode(request), "IT-142");
  assert.equal(drillRequestNumber(request, "requests"), "IT-142");
});

test("comparison drill-downs keep the period's own row count and visit filters", () => {
  const comparison = {
    days: 7 as const,
    date_key: "created_at",
    current: { from: "2026-12-09", to: "2026-12-15" },
    previous: {
      from: "2026-12-02",
      to: "2026-12-08",
      total: { ...result.total, count: 7, values: [7], empty_count: 2 },
    },
    changes: [{ absolute: "12", relative: "1.71428571" }],
  };
  const card: TCardResult = { ...result, kind: "number", groups: [], comparison };
  for (const key of ["current", "previous"]) {
    const clicked = point({ key });
    const filters = { priority__in: "high" };
    assert.deepEqual(drillQuery(clicked, false, filters), { group: key, filters });
    assert.equal(drillExpectedCount(card, clicked, false), key === "current" ? 19 : 7);
    assert.equal(drillExpectedCount(card, clicked, true), key === "current" ? 4 : 2);
  }
});

test("approval drill opens the request by number and counts elapsed minutes from step activation", () => {
  const step = { number: 2, of: 3, name: "Finance" };
  const assignment = { id: "a1", step, waiting_since: "2026-12-17T12:30:00+03:00", for: null };
  const approval: TDrillItem = {
    id: assignment.id,
    name: "Travel",
    project_id: "p1",
    kind: "request",
    pz: { number: "HR-33", assignment },
  };
  assert.equal(drillItemCode(approval), "HR-33");
  assert.equal(drillRequestNumber(approval, "pending_approvals"), "HR-33");
  assert.equal(approvalWaitMinutes(assignment.waiting_since, Date.parse("2026-12-20T10:00:59Z")), 72 * 60 + 30);
  assert.equal(approvalWaitMinutes(assignment.waiting_since, Date.parse("2026-12-17T09:29:59Z")), 0);
});
