// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TResolveRow } from "../types";
import { groupToResolve } from "./groups";
import type { TResolveDisplay } from "./groups";

type TOd = TResolveRow["od"];

const IT = { id: "d1", code: "IT", label: "Information technology" };
const HR = { id: "d2", code: "HR", label: "Human resources" };
const LAPTOP = { id: "t1", label: "New laptop", icon: {} } as TOd["type"];
const TRAVEL = { id: "t2", label: "Travel booking", icon: {} } as TOd["type"];

const request = (
  name: string,
  standard: TOd["status"]["standard"],
  group: TOd["group"],
  values: Partial<TOd> = {},
  priority: TResolveRow["priority"] = "none"
) =>
  ({
    name,
    priority,
    od: { status: { standard }, group, can_take: group !== "mine", type: LAPTOP, department: IT, ...values },
  }) as TResolveRow;

const REQUESTS = [
  request("waiting", "waiting_for_requester", "mine", { type: TRAVEL, department: HR }, "low"),
  request("working", "in_progress", "mine", {}, "urgent"),
  request("laptop", "open", "unassigned", {}, "low"),
  request("trip", "open", "unassigned", { type: TRAVEL, department: HR }, null),
  request("screen", "open", "unassigned"),
];

const shown = (rows: TResolveRow[], groupBy: TResolveDisplay["groupBy"]) =>
  groupToResolve(rows, { groupBy }).map(({ key, rows: own }) => `${key}: ${own.map(({ name }) => name).join(", ")}`);

test("by assignment: what is mine, then what nobody has, for each department in the order of their names", () => {
  assert.deepEqual(shown(REQUESTS, "assignment"), ["mine: waiting, working", "d2: trip", "d1: laptop, screen"]);
});

test("by assignment without one of the two parts", () => {
  assert.deepEqual(shown(REQUESTS.slice(0, 2), "assignment"), ["mine: waiting, working"]);
  assert.deepEqual(shown(REQUESTS.slice(2, 3), "assignment"), ["d1: laptop"]);
});

test("by status, in the order a request passes through them", () => {
  assert.deepEqual(shown(REQUESTS, "status"), [
    "open: laptop, trip, screen",
    "in_progress: working",
    "waiting_for_requester: waiting",
  ]);
});

test("by request type, in the order of their names", () => {
  assert.deepEqual(shown(REQUESTS, "type"), ["t1: working, laptop, screen", "t2: waiting, trip"]);
});

test("by priority, the most urgent first", () => {
  assert.deepEqual(shown(REQUESTS, "priority"), ["urgent: working", "low: waiting, laptop", "none: trip, screen"]);
});

test("nothing to show", () => {
  assert.deepEqual(shown([], "assignment"), []);
});
