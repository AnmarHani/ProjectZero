// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TAction, TResult } from "./ask";
import {
  change,
  commonPlace,
  kindOf,
  marksOf,
  missing,
  rowsOf,
  selection,
  setPlace,
  stepsOf,
  tally,
  toggle,
  toggleAll,
  valueOf,
  withResults,
} from "./confirm";

const action = (n: number, more: Partial<TAction> = {}): TAction => ({
  n,
  signed: `signed-${n}`,
  kind: "item.create",
  checked: true,
  can_run: true,
  why_not: null,
  fields: { project_id: "web", title: `Task ${n}`, state_id: "todo", assignee_ids: ["lina"] },
  thing: null,
  before: {},
  from: { kind: "sticky", n },
  readers: { project_id: "web", members: 14 },
  marks: [],
  needs: [],
  after: [],
  ...more,
});

const result = (n: number, state: TResult["state"]): TResult => ({
  n,
  state,
  code: state === "done" ? null : "no_right",
  message: "",
  fields: [],
  thing: null,
  now: {},
});

test("every row that can run starts checked, and Confirm sends nothing that was not changed", () => {
  const rows = rowsOf([action(1), action(2), action(3)]);
  assert.deepEqual(selection(rows), { count: 3, of: 3, state: "all" });
  assert.deepEqual(stepsOf(rows), [
    { signed: "signed-1", fields: {}, anyway: false },
    { signed: "signed-2", fields: {}, anyway: false },
    { signed: "signed-3", fields: {}, anyway: false },
  ]);
});

test("the owner's example: the third unchecked gives 4 of 5 and the half sign", () => {
  const rows = toggle(rowsOf([1, 2, 3, 4, 5].map((n) => action(n))), 3, false);
  assert.deepEqual(selection(rows), { count: 4, of: 5, state: "some" });
  assert.deepEqual(
    stepsOf(rows).map(({ signed }) => signed),
    ["signed-1", "signed-2", "signed-4", "signed-5"]
  );
  // From the half sign, Select all checks all, and then unchecks all.
  const all = toggleAll(rows);
  assert.equal(selection(all).state, "all");
  assert.equal(selection(toggleAll(all)).state, "none");
});

test("a row that cannot run, or needs a value, is not checked and does not count", () => {
  const rows = rowsOf([
    action(1),
    action(2, { can_run: false, why_not: "You can read Website relaunch but not add work items to it." }),
    action(3, { fields: { project_id: "web", title: "" }, needs: ["title"] }),
  ]);
  assert.deepEqual(selection(rows), { count: 1, of: 1, state: "all" });
  assert.deepEqual(missing(rows[2]), ["title"]);
  assert.equal(selection(toggleAll(toggleAll(rows))).count, 1);
  // Once it has a title it can be checked.
  const titled = [rows[0], rows[1], change(rows[2], "title", "Renew the domain")];
  assert.deepEqual(missing(titled[2]), []);
  assert.equal(selection(toggle(titled, 3, true)).count, 2);
});

test("unchecking a row unchecks what waits for it, and checking one checks what it waits for", () => {
  const rows = rowsOf([action(1), action(2, { after: [1] }), action(3, { after: [2] }), action(4)]);
  const off = toggle(rows, 1, false);
  assert.deepEqual(
    off.map(({ checked }) => checked),
    [false, false, false, true]
  );
  const on = toggle(off, 3, true);
  assert.deepEqual(
    on.map(({ checked }) => checked),
    [true, true, true, true]
  );
});

test("an edited value is sent, a value set back to the proposal is not", () => {
  const [row] = rowsOf([action(1)]);
  const edited = change(change(row, "title", "Call the print shop"), "priority", "high");
  assert.deepEqual(stepsOf([edited])[0].fields, { title: "Call the print shop", priority: "high" });
  assert.deepEqual(stepsOf([change(edited, "title", "Task 1")])[0].fields, { priority: "high" });
});

test("a move to another project clears its status, labels and the people who are not members there", () => {
  const [row] = rowsOf([
    action(1, {
      fields: { project_id: "web", title: "T", state_id: "todo", label_ids: ["a"], assignee_ids: ["lina", "omar"] },
    }),
  ]);
  const moved = change(row, "project_id", "fair", ["omar"]);
  assert.equal(valueOf(moved, "state_id"), null);
  assert.deepEqual(valueOf(moved, "assignee_ids"), ["omar"]);
  assert.deepEqual(
    marksOf(moved).map(({ field, code }) => [field, code]),
    [
      ["state_id", "cleared"],
      ["label_ids", "cleared"],
      ["assignee_ids", "cleared"],
    ]
  );
  // Choosing a status takes its mark away.
  assert.equal(marksOf(change(moved, "state_id", "doing")).length, 2);
  assert.deepEqual(stepsOf([moved])[0].fields, {
    project_id: "fair",
    state_id: null,
    label_ids: null,
    assignee_ids: ["omar"],
  });
});

test("Create in turns new work items into personal tasks and back", () => {
  const rows = rowsOf([
    action(1, { fields: { project_id: "web", title: "A", target_date: "2026-12-24" } }),
    action(2, { kind: "personal.create", fields: { title: "B", due_on: "2026-12-25", done: true }, readers: null }),
  ]);
  assert.equal(commonPlace(rows), undefined);

  const personal = setPlace(rows, null);
  assert.equal(commonPlace(personal), null);
  assert.deepEqual(personal.map(kindOf), ["personal.create", "personal.create"]);
  // The date of the work item is the due date of the personal task.
  assert.equal(valueOf(personal[0], "due_on"), "2026-12-24");
  assert.deepEqual(
    stepsOf(personal).map(({ fields }) => fields),
    [{ project_id: null }, {}]
  );

  const inFair = setPlace(personal, "fair");
  assert.equal(commonPlace(inFair), "fair");
  assert.deepEqual(inFair.map(kindOf), ["item.create", "item.create"]);
  assert.equal(valueOf(inFair[1], "target_date"), "2026-12-25");
  assert.equal(stepsOf(inFair)[1].fields.project_id, "fair");
});

test("a new work item without a project waits for one", () => {
  const rows = rowsOf([action(1, { fields: { project_id: null, title: "A" }, needs: ["project_id"] })]);
  assert.deepEqual(missing(rows[0]), ["project_id"]);
  assert.equal(rows[0].checked, false);
  assert.equal(selection(setPlace(rows, "web")).of, 1);
});

test("after a Confirm a done row is locked and a refused one can be confirmed again", () => {
  const rows = toggle(rowsOf([action(1), action(2), action(3)]), 3, false);
  const after = withResults(rows, [result(1, "done"), result(2, "failed")]);
  assert.deepEqual(tally(after), { done: 1, notDone: 1 });
  assert.deepEqual(selection(after), { count: 1, of: 2, state: "some" });
  assert.deepEqual(
    stepsOf(after).map(({ signed }) => signed),
    ["signed-2"]
  );
});

test("a value changed meanwhile runs again only with Change it anyway", () => {
  const after = withResults(rowsOf([action(1)]), [result(1, "changed")]);
  assert.equal(selection(after).count, 0);
  const anyway = toggle(after, 1, true);
  assert.deepEqual(stepsOf(anyway), [{ signed: "signed-1", fields: {}, anyway: true }]);
});
