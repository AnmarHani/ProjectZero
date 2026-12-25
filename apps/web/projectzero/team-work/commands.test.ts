// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { overviewRows, takenBy, unassignedFirst } from "./commands";
import type { TTeamItem } from "./commands";

function item(id: string, taken = false): TTeamItem {
  return {
    id,
    name: id,
    ref: id,
    kind: "task",
    place: { id, kind: "project", label: id },
    status: { group: "started", label: "Open" },
    assignees: taken ? [{ id: "a", display_name: "Noura" }] : [],
    target: null,
    due: null,
    can: taken ? ["join"] : ["take"],
  };
}

test("untaken items appear first without changing the queue inside either part", () => {
  const rows = [item("1", true), item("2"), item("3", true), item("4")];
  assert.deepEqual(
    unassignedFirst(rows).map(({ id }) => id),
    ["2", "4", "1", "3"]
  );
  assert.equal(rows[0].id, "1");
});

test("the overview includes up to five items across teams, including later teams with untaken work", () => {
  const first = { id: "a", label: "Operations" },
    second = { id: "b", label: "Purchasing" };
  const rows = overviewRows([
    { team: first, items: [item("1"), item("2", true), item("3", true), item("4", true), item("5", true)] },
    { team: second, items: [{ ...item("6"), kind: "request" }] },
  ]);
  assert.deepEqual(
    rows.map(({ id }) => id),
    ["1", "6", "2", "3", "4"]
  );
  assert.equal(rows[1].team, second);
  assert.equal(rows[1].kind, "request");
  assert.deepEqual(overviewRows([]), []);
});

test("only an already-taken conflict names the winner and offers to join", () => {
  const details = { by: { id: "1", display_name: "هدى" } };
  assert.equal(takenBy({ code: "already_taken", details }), "هدى");
  assert.equal(takenBy({ code: "already_taken", details: { by: "Pia" } }), "Pia");
  assert.equal(takenBy({ code: "already_taken", details: {} }), undefined);
  assert.equal(takenBy({ code: "assignment_changed", details }), undefined);
});
