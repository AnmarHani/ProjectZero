// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { exportQuery, fileNameOf, savedViewId, switchedOnColumns } from "./query";

test("the query keeps the filters and the order and leaves out the paging", () => {
  const params = {
    filters: '{"and":[{"state_group__in":"started"}]}',
    order_by: "-priority",
    sub_issue: false,
    group_by: "state",
    sub_group_by: "priority",
    layout: "kanban",
    cursor: "100:0:0",
    per_page: "100",
    cycle: "c1",
  };
  assert.deepEqual(exportQuery(params), {
    filters: '{"and":[{"state_group__in":"started"}]}',
    order_by: "-priority",
    sub_issue: false,
    cycle: "c1",
  });
  assert.deepEqual(exportQuery(undefined), {});
});

test("the columns are the display properties that are switched on", () => {
  const shown = { key: true, state: true, priority: false, customproperty_price: true, labels: undefined };
  assert.deepEqual(switchedOnColumns(shown), ["key", "state", "customproperty_price"]);
  assert.deepEqual(switchedOnColumns(undefined), []);
});

test("only a saved view is named to the server", () => {
  assert.equal(savedViewId("0b0e3a3c-6f0e-4d6b-8c2a-3f6b0a9b5c11"), "0b0e3a3c-6f0e-4d6b-8c2a-3f6b0a9b5c11");
  assert.equal(savedViewId("all-issues"), null);
  assert.equal(savedViewId(undefined), null);
});

test("the file keeps the name the server gave it", () => {
  assert.equal(fileNameOf('attachment; filename="Web 2026-12-18.xlsx"'), "Web 2026-12-18.xlsx");
  const arabic = "attachment; filename*=utf-8''%D8%A7%D9%84%D9%88%D9%8A%D8%A8%202026-12-18.csv";
  assert.equal(fileNameOf(arabic), "الويب 2026-12-18.csv");
  assert.equal(fileNameOf("attachment; filename*=utf-8''%E0%A4%A"), undefined);
  assert.equal(fileNameOf(undefined), undefined);
});
