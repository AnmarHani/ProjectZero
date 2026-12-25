// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TAction, TPlan, TResult } from "./ask";
import type { TMessage } from "./assistant.store";
import { canCheck, change, changeField, isChecked, placeOf, rowsOf, stepsOf, toggleAll, withResults } from "./confirm";
import { followUp, proposed } from "./follow-up";

const item: TAction = {
  n: 1,
  signed: "signed",
  kind: "item.change",
  checked: true,
  can_run: true,
  why_not: null,
  fields: { item_id: "x", priority: "high" },
  thing: { id: "x", kind: "item", project_id: "p", title: "Example" },
  before: { priority: "low" },
  from: null,
  readers: null,
  marks: [],
  needs: [],
  after: [],
};

const message = (kind: TPlan["target"]["kind"], steps: TAction[], results: TResult[] | null = null) =>
  ({ answer: { status: "ready", plan: { id: "q", target: { kind }, steps } }, results }) as TMessage;

test("only open task proposals, never request drafts or approvals, can be revised by a follow-up", () => {
  assert.deepEqual(followUp(message("project", [item])), { plan: ["signed"], lines: [] });
  assert.equal(followUp(message("project", [{ ...item, kind: "item.comment" }])).plan, null);
  assert.equal(followUp(message("personal", [{ ...item, kind: "personal.move" }])).plan, null);
  assert.equal(followUp(message("request", [{ ...item, kind: "request.draft" }])).plan, null);
  assert.equal(followUp(message("approvals", [{ ...item, kind: "request.approve" }])).plan, null);
  assert.equal(followUp(message("personal", [{ ...item, kind: "request.send" }])).plan, null);
});

test("follow-up numbers match visible find rows or successfully committed actions", () => {
  const found = { answer: { status: "ready", filter: {} }, findIds: ["first", "second"] } as TMessage;
  assert.deepEqual(followUp(found).lines, [
    { n: 1, kind: "item", id: "first" },
    { n: 2, kind: "item", id: "second" },
  ]);
  const results = [
    { n: 2, state: "done", thing: { kind: "item", id: "second" } },
    { n: 3, state: "failed", thing: { kind: "item", id: "third" } },
  ] as TResult[];
  assert.deepEqual(followUp(message("project", [item], results)), {
    plan: null,
    lines: [{ n: 2, kind: "item", id: "second" }],
  });
});

test("changes edit only the proposed fields and comments need actual text", () => {
  const [row] = rowsOf([item]);
  assert.equal(placeOf(row), "p");
  assert.ok(proposed(row, "priority"));
  assert.ok(!proposed(row, "title"));
  const comment = rowsOf([
    { ...item, kind: "item.comment", checked: false, fields: { item_id: "x", text: "Summary" } },
  ]);
  assert.ok(!isChecked(comment[0]));
  assert.ok(!canCheck(changeField(comment, 1, "text", "  ")[0]));
});

test("a personal move needs the reader count for its selected destination and sends only the edit", () => {
  const proposal: TAction = {
    ...item,
    kind: "personal.move",
    fields: { task_id: "t", project_id: "p" },
    readers: { project_id: "p", members: 7 },
  };
  const [move] = rowsOf([proposal]);
  assert.equal(move.moveReaders, 7);
  assert.ok(isChecked(move));
  const failed: TResult = {
    n: 1,
    state: "failed",
    code: "move_changed",
    message: "",
    fields: [],
    thing: null,
    now: {},
  };
  const stale = withResults([move], [failed]);
  assert.deepEqual(stepsOf(toggleAll(stale)), []);
  assert.ok(isChecked(withResults([move], [{ ...failed, code: "not_done" }])[0]));
  const edited = change(move, "project_id", "q", ["owner", "viewer", "member", "viewer"]);
  assert.equal(edited.moveReaders, 3);
  assert.deepEqual(stepsOf([edited]), [{ signed: "signed", fields: { project_id: "q" }, anyway: false }]);
  for (const row of [
    change(edited, "project_id", null),
    change(edited, "project_id", "unknown"),
    change(edited, "project_id", "empty", []),
    rowsOf([{ ...proposal, readers: { project_id: "other", members: 9 } }])[0],
  ]) {
    assert.ok(!canCheck(row));
    assert.deepEqual(stepsOf([row]), []);
  }
});
