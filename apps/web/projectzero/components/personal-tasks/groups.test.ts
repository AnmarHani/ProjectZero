// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPersonalTask } from "@/projectzero/services/personal-task.service";
import { EIssueLayoutTypes } from "@plane/types";
import { changeOnDrop, dayAfter, DEFAULT_DISPLAY, groupTasks } from "./groups";
import type { TDisplay } from "./groups";

const NOW = new Date(2026, 11, 28, 23, 30);

const task = (title: string, values: Partial<TPersonalTask> = {}): TPersonalTask => ({
  id: title,
  title,
  notes: "",
  due_on: null,
  priority: "none",
  checklist: [],
  remind_at: null,
  repeat: null,
  created_at: "2026-12-01T08:00:00Z",
  done_at: null,
  ...values,
});

const shown = (tasks: TPersonalTask[], display: Partial<TDisplay> = {}) =>
  groupTasks(tasks, { ...DEFAULT_DISPLAY, ...display }, NOW).map(
    ({ key, tasks: inGroup }) => `${key}: ${inGroup.map(({ title }) => title).join(", ")}`
  );

test("days are counted in the person's own time zone, across a new year", () => {
  assert.equal(dayAfter(NOW, 0), "2026-12-28");
  assert.equal(dayAfter(NOW, 7), "2027-01-04");
});

test("by due date", () => {
  const tasks = [
    task("in 8 days", { due_on: "2027-01-05" }),
    task("in 7 days", { due_on: "2027-01-04" }),
    task("tomorrow", { due_on: "2026-12-29" }),
    task("today", { due_on: "2026-12-28" }),
    task("yesterday", { due_on: "2026-12-27" }),
    task("some day"),
    task("finished first", { due_on: "2026-12-01", done_at: "2026-12-02T08:00:00Z" }),
    task("finished last", { done_at: "2026-12-03T08:00:00Z" }),
  ];
  assert.deepEqual(shown(tasks), [
    "overdue: yesterday",
    "today: today",
    "next_7_days: tomorrow, in 7 days",
    "later: in 8 days",
    "no_date: some day",
    "done: finished last, finished first",
  ]);
});

test("by priority, and without groups", () => {
  const tasks = [
    task("b", { priority: "low", due_on: "2027-01-05" }),
    task("a", { priority: "urgent", created_at: "2026-12-02T08:00:00Z" }),
    task("c", { priority: "low", due_on: "2026-12-29" }),
    task("d", { done_at: "2026-12-03T08:00:00Z" }),
  ];
  assert.deepEqual(shown(tasks, { groupBy: "priority", showDone: false }), ["urgent: a", "low: c, b", "none: "]);
  assert.deepEqual(shown(tasks, { groupBy: "none" }), ["all: c, b, a", "done: d"]);
  assert.deepEqual(shown(tasks, { groupBy: "none", orderBy: "priority", showDone: false }), ["all: a, c, b"]);
  assert.deepEqual(shown(tasks, { groupBy: "none", orderBy: "title", showDone: false }), ["all: a, b, c"]);
  assert.deepEqual(shown(tasks, { groupBy: "none", orderBy: "created", showDone: false }), ["all: a, b, c"]);
});

test("there is always a place to add a task", () => {
  assert.deepEqual(shown([]), ["today: ", "no_date: "]);
  assert.deepEqual(shown([], { groupBy: "priority" }), ["none: "]);
});

test("a board shows every column that takes a card", () => {
  const board = { layout: EIssueLayoutTypes.KANBAN };
  assert.deepEqual(shown([], board), ["today: ", "next_7_days: ", "later: ", "no_date: ", "done: "]);
  assert.deepEqual(shown([], { ...board, groupBy: "none" }), ["all: ", "done: "]);
});

test("dropping a card gives it what the column stands for", () => {
  const open = task("open", { due_on: "2026-12-28", priority: "low" });
  const late = task("late", { due_on: "2026-12-01" });
  const done = task("done", { due_on: "2026-12-28", done_at: "2026-12-03T08:00:00Z" });
  const drop = (card: TPersonalTask, on: string, groupBy: TDisplay["groupBy"] = "due_date") => {
    const display = { ...DEFAULT_DISPLAY, layout: EIssueLayoutTypes.KANBAN, groupBy };
    const group = groupTasks([open, late, done], display, NOW).find(({ key }) => key === on);
    return group && changeOnDrop(card, group);
  };
  assert.equal(drop(open, "today"), undefined);
  assert.equal(drop(open, "overdue"), undefined);
  assert.deepEqual(drop(open, "next_7_days"), { due_on: "2026-12-29" });
  assert.deepEqual(drop(open, "later"), { due_on: "2027-01-05" });
  assert.deepEqual(drop(open, "no_date"), { due_on: null });
  assert.deepEqual(drop(open, "done"), { done: true });
  assert.deepEqual(drop(done, "today"), { due_on: "2026-12-28", done: false });
  assert.deepEqual(drop(open, "urgent", "priority"), { priority: "urgent" });
  assert.deepEqual(drop(done, "all", "none"), { done: false });
});
