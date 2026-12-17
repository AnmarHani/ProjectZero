// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TRequestRow } from "../types";
import { DEFAULT_DISPLAY, groupRequests } from "./groups";
import type { TDisplay } from "./groups";

type TOd = TRequestRow["od"];

const IT = { id: "d1", code: "IT", label: "IT" };
const HR = { id: "d2", code: "HR", label: "Human resources" };
const LAPTOP = { id: "t1", label: "New laptop", icon: {} } as TOd["type"];
const TRAVEL = { id: "t2", label: "Travel booking", icon: {} } as TOd["type"];

const request = (name: string, standard: TOd["status"]["standard"], group: TOd["group"], values: Partial<TOd> = {}) =>
  ({
    id: name,
    name,
    created_at: "2026-12-01T08:00:00Z",
    updated_at: "2026-12-01T08:00:00Z",
    od: { status: { standard }, group, type: LAPTOP, department: IT, ...values },
  }) as TRequestRow;

const REQUESTS = [
  request("draft", "draft", "draft", { type: TRAVEL, department: HR }),
  request("open", "open", "under_way"),
  request("cancelled", "cancelled", "closed", { type: TRAVEL, department: HR }),
  request("resolved", "resolved", "needs_you"),
  request("waiting", "waiting_for_approval", "under_way", { type: TRAVEL, department: HR }),
  request("rejected", "rejected", "closed"),
];

const shown = (requests: TRequestRow[], display: Partial<TDisplay> = {}) =>
  groupRequests(requests, { ...DEFAULT_DISPLAY, ...display }).map(
    ({ key, rows }) => `${key}: ${rows.map(({ name }) => name).join(", ")}`
  );

test("by stage, with drafts last", () => {
  assert.deepEqual(shown(REQUESTS), [
    "needs_you: resolved",
    "under_way: open, waiting",
    "closed: cancelled, rejected",
    "draft: draft",
  ]);
});

test("by status, in the order a request passes through them", () => {
  assert.deepEqual(shown(REQUESTS, { groupBy: "status" }), [
    "draft: draft",
    "waiting_for_approval: waiting",
    "open: open",
    "resolved: resolved",
    "rejected: rejected",
    "cancelled: cancelled",
  ]);
});

test("by request type and by department, in the order of their names", () => {
  assert.deepEqual(shown(REQUESTS, { groupBy: "type" }), [
    "t1: open, resolved, rejected",
    "t2: draft, cancelled, waiting",
  ]);
  assert.deepEqual(shown(REQUESTS, { groupBy: "department" }), [
    "d2: draft, cancelled, waiting",
    "d1: open, resolved, rejected",
  ]);
});

test("closed requests can be hidden in every grouping", () => {
  const hidden = (groupBy: TDisplay["groupBy"]) => shown(REQUESTS, { groupBy, showClosed: false });
  assert.deepEqual(hidden("stage"), ["needs_you: resolved", "under_way: open, waiting", "draft: draft"]);
  assert.deepEqual(hidden("status"), [
    "draft: draft",
    "waiting_for_approval: waiting",
    "open: open",
    "resolved: resolved",
  ]);
  assert.deepEqual(hidden("type"), ["t1: open, resolved", "t2: draft, waiting"]);
  assert.deepEqual(hidden("department"), ["d2: draft, waiting", "d1: open, resolved"]);
  assert.deepEqual(hidden("none"), ["all: draft, open, resolved, waiting"]);
});

test("the order inside a group", () => {
  const requests = [
    { ...request("Laptop 10", "open", "under_way"), created_at: "2026-12-01", updated_at: "2026-12-09" },
    { ...request("Laptop 2", "open", "under_way"), created_at: "2026-12-03", updated_at: "2026-12-04" },
    { ...request("Desk", "open", "under_way"), created_at: "2026-12-02", updated_at: "2026-12-05" },
  ];
  assert.deepEqual(shown(requests), ["under_way: Laptop 2, Desk, Laptop 10"]);
  assert.deepEqual(shown(requests, { orderBy: "updated" }), ["under_way: Laptop 10, Desk, Laptop 2"]);
  assert.deepEqual(shown(requests, { orderBy: "title" }), ["under_way: Desk, Laptop 2, Laptop 10"]);
});

test("nothing to show", () => {
  assert.deepEqual(shown([]), []);
  assert.deepEqual(shown([REQUESTS[2]], { showClosed: false }), []);
});
