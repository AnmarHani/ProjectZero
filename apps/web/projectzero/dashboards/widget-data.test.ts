// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { drillExpectedCount, drillQuery } from "./drill";
import { changeKind, describe, emptySpec, problems, serializeSpec } from "./editor/spec";
import { dataWidgets } from "./text-variables";
import { calendarMonth, goalRatio } from "./widget-data";
import type { TCard, TCardResult, TCardSpec } from "./types";

test("task list serializes just its allowed keys, orders and columns", () => {
  const filters = { department__in: "a,b" };
  const spec = changeKind({ ...emptySpec("bar", "requests"), filters }, "task_list");
  assert.deepEqual(serializeSpec("task_list", { ...spec, target: 12, measures: [{ fn: "count" }] }), {
    source: "requests",
    filters,
    limit: 10,
    sort: "due",
    columns: ["ref", "name", "status", "due"],
  });
  for (const patch of [
    { limit: 4 },
    { limit: 51 },
    { limit: 10.5 },
    { columns: [] },
    { columns: ["name", "name"] },
    { sort: "label" },
  ] as TCardSpec[])
    assert.ok(problems("task_list", { ...spec, ...patch }).length);
  assert.deepEqual(problems("task_list", { ...spec, limit: 50, columns: ["place"], sort: "oldest" }), []);
});

test("calendar date choices respect the source and visible custom fields", () => {
  const request = emptySpec("calendar", "requests");
  assert.equal(request.date_key, "submitted_at");
  assert.equal(emptySpec("calendar", "work_items").date_key, "target_date");
  assert.ok(problems("calendar", { ...request, date_key: "target_date" }).length);
  const key = "customproperty_11111111-1111-4111-8111-111111111111";
  const custom = changeKind({ ...request, date_key: key }, "calendar");
  assert.equal(custom.date_key, key);
  assert.deepEqual(problems("calendar", custom, { customDateKeys: new Set([key]) }), []);
  assert.ok(problems("calendar", custom, { customDateKeys: new Set() }).length);
  assert.ok(!describe(custom, {}, "ar").includes(key));
});

test("calendar month uses local dates through leap days and year boundaries", () => {
  const feb = calendarMonth("2024-02-01", "ar");
  assert.equal(feb.days.length, 29);
  assert.equal(feb.start, 4);
  assert.equal(feb.days[28].key, "2024-02-29");
  assert.equal(calendarMonth("2026-01-01", "en").previous, "2025-12");
  assert.equal(calendarMonth("2026-12-01", "en").next, "2027-01");
  const point = { ...feb.days[28], isOther: false };
  assert.deepEqual(drillQuery(point, false, { priority: "high" }), {
    filters: { priority: "high" },
    group: "2024-02-29",
  });
  const result: TCardResult = {
    kind: "calendar",
    days: { "2024-02-29": 12 },
    computed_at: "2024-02-29T12:00:00Z",
    measures: [{ fn: "count", unit: null, label: "Items" }],
    groups: [],
    combined: null,
    total: { count: 12, values: [12], combined: null, empty_count: 0 },
    ignored: [],
    truncated: false,
    scope_notice: false,
    error: null,
  };
  assert.equal(drillExpectedCount(result, point, false), 12);
});

test("goals require one measure and a positive target, preserve zero and show values above the target", () => {
  const goal = emptySpec("goal");
  for (const target of [null, 0, -1]) assert.ok(problems("goal", { ...goal, target }).length);
  assert.ok(problems("goal", { ...goal, measures: [{ fn: "count" }, { fn: "count" }] }).length);
  assert.equal(goalRatio(null, 10), null);
  assert.equal(goalRatio(0, 10), 0);
  assert.equal(goalRatio("125", 100), 1.25);
  const widgets = ["goal", "calendar", "task_list", "text", "group"].map((kind) => ({ id: kind, kind })) as TCard[];
  assert.deepEqual(
    dataWidgets(widgets, "other").map(({ id }) => id),
    ["goal"]
  );
});
