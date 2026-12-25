// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { canMove, columnsOf, groupsOf, settings } from "./groups";
import type { TRow, TStatus } from "./groups";

const person = { id: "one", display_name: "Omar" };
const another = { id: "two", display_name: "Omar" };
const shared = {
  assignees: [person, another],
  requester: person,
  team: { id: "desk" },
  type: { id: "repair" },
  priority: "high",
  status: { standard: "in_progress" },
} as TRow;
const open = {
  ...shared,
  requester: another,
  team: null,
  assignees: [],
  status: { id: "open", standard: "open", label: "Open" },
} as TRow;

test("a stale filter or group falls back to all requests grouped by status", () => {
  assert.deepEqual(settings(new URLSearchParams("filter=bad&group=wrong")), {
    filter: "all",
    group: "status",
    type: undefined,
    team: undefined,
  });
  assert.deepEqual(settings(new URLSearchParams("type=repair&team=desk&group=team&filter=late&request=IT-42")), {
    filter: "late",
    group: "team",
    type: "repair",
    team: "desk",
  });
});

test("group by identity, including every resolver, while preserving server order", () => {
  const rows = [shared, open];
  assert.deepEqual(groupsOf(rows, "resolver"), [
    { key: "one", rows: [shared] },
    { key: "two", rows: [shared] },
    { key: "", rows: [open] },
  ]);
  assert.deepEqual(
    groupsOf(rows, "requester").map(({ key }) => key),
    ["one", "two"]
  );
  assert.deepEqual(
    groupsOf(rows, "status").map(({ key }) => key),
    ["in_progress", "open"]
  );
  assert.deepEqual(
    groupsOf(rows, "team").map(({ key }) => key),
    ["desk", ""]
  );
  assert.deepEqual(groupsOf(rows, "priority"), [{ key: "high", rows }]);
  assert.deepEqual(groupsOf(rows, "type"), [{ key: "repair", rows }]);
});

const statuses: TStatus[] = [
  { id: "approval", standard: "waiting_for_approval", label: "Waiting for approval" },
  { id: "open", standard: "open", label: "Open" },
  { id: "doing", standard: "in_progress", label: "In progress" },
  { id: "review", standard: "in_progress", label: "In review" },
  { id: "closed", standard: "closed", label: "Closed" },
];
const [approval, opened, doing, review, closed] = statuses;

test("a card moves between working statuses as the status menu allows", () => {
  const free = { status: opened, assignees: [], can: ["take", "status"] } as unknown as TRow;
  const taken = { status: doing, assignees: [person], can: ["status"] } as unknown as TRow;
  assert.equal(canMove(free, doing), false, "in work, nobody would have it");
  assert.equal(canMove(taken, review), true);
  assert.equal(canMove(taken, opened), true);
  assert.equal(canMove(taken, doing), false, "it is there already");
  assert.equal(canMove(taken, closed), false);
  assert.equal(canMove(taken, approval), false);
  assert.equal(canMove({ ...taken, can: [] }, review), false);
});

test("the board shows the statuses that hold a request or may take one, in their order", () => {
  const waiting = { status: approval } as TRow;
  const columns = columnsOf([waiting], statuses);
  assert.deepEqual(
    columns.map(({ status }) => status.id),
    ["approval", "open", "doing", "review"]
  );
  assert.deepEqual(columns[0].rows, [waiting]);
});
