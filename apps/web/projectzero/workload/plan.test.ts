// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { dropped, hoursText } from "./plan";
import type { TTask } from "./workload.service";

const TODAY = "2026-12-21";
const task = (start_date: string | null, target_date: string | null, assignees = ["sara"]) =>
  ({ start_date, target_date, assignees }) as TTask;
const move = (it: TTask, from: string, to: string, person = "sara") =>
  dropped(it, { person: "sara", date: from }, { person, date: to }, TODAY);

test("work moves as a whole, by the days between the two cells", () => {
  assert.deepEqual(move(task("2026-12-22", "2026-12-24"), "2026-12-23", "2026-12-28"), {
    assignee_ids: ["sara"],
    start_date: "2026-12-27",
    target_date: "2026-12-29",
  });
});

test("work without a start and late work move from today", () => {
  const open = move(task(null, "2026-12-22"), "2026-12-21", "2026-12-23");
  assert.deepEqual([open.start_date, open.target_date], ["2026-12-23", "2026-12-24"]);
  const late = move(task("2026-12-01", "2026-12-04"), "2026-12-21", "2026-12-25");
  assert.deepEqual([late.start_date, late.target_date], ["2026-12-25", "2026-12-25"]);
});

test("nothing moves before today, and no start is made up", () => {
  const week = move(task(null, "2026-12-29"), "2026-12-28", "2026-12-21");
  assert.deepEqual([week.start_date, week.target_date], [null, "2026-12-22"]);
  const early = move(task("2026-12-28", "2026-12-28"), "2026-12-28", "2026-12-20");
  assert.deepEqual([early.start_date, early.target_date], [TODAY, TODAY]);
});

test("another person takes the place of the first, and the dates stay", () => {
  const given = move(task("2026-12-01", "2026-12-22", ["sara", "omar"]), "2026-12-21", "2026-12-21", "omar");
  assert.deepEqual(given, { assignee_ids: ["omar"], start_date: "2026-12-01", target_date: "2026-12-22" });
});

test("hours are short, with the same digits in both languages", () => {
  assert.equal(hoursText(400, "en"), "6.7");
  assert.equal(hoursText(480, "ar"), "8");
});
