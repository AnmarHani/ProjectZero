// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TTimer, TWeek } from "@/orgdesk/services/time.service";
import { clockOf, dayHead, shiftWeek, weekLabel, withRunning } from "./week";

const DAYS = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-07", "2026-11-08"];
const item = { id: "i1", name: "Home page", project_id: "p1", project_identifier: "WEB", sequence_id: 4 };

test("weeks move by seven days, across months and years", () => {
  assert.equal(shiftWeek("2026-11-02", 1), "2026-11-09");
  assert.equal(shiftWeek("2026-11-02", -1), "2026-10-26");
  assert.equal(shiftWeek("2026-12-28", 1), "2027-01-04");
});

test("a cell says hours and minutes, and nothing when empty", () => {
  assert.equal(clockOf(65), "1:05");
  assert.equal(clockOf(600), "10:00");
  assert.equal(clockOf(0), "");
});

test("days are said in the reader's language", () => {
  assert.deepEqual(dayHead("2026-11-02", "en"), { weekday: "Mon", date: "Nov 2" });
  assert.match(weekLabel(DAYS, "en"), /^Nov 2\s*–\s*8, 2026$/);
});

test("the running timer counts on the day it started", () => {
  const week: TWeek = {
    start: DAYS[0],
    days: DAYS,
    today: DAYS[2],
    rows: [
      { item, minutes: [30, 0, 0, 0, 0, 0, 0], total: 30, running: true },
      { item: null, minutes: [0, 0, 10, 0, 0, 0, 0], total: 10, running: false },
    ],
    totals: [30, 0, 10, 0, 0, 0, 0],
    total: 40,
  };
  const started = Date.parse("2026-11-02T09:00:00Z");
  const timer = {
    running: { id: "e1", item_id: "i1", entry_date: DAYS[0], started_at: "2026-11-02T09:00:00Z", item },
    asks: [],
    can_log: true,
  } as unknown as TTimer;
  const shown = withRunning(week, timer, started + 45 * 60_000);
  assert.deepEqual(shown.rows[0].minutes, [75, 0, 0, 0, 0, 0, 0]);
  assert.equal(shown.rows[0].total, 75);
  assert.deepEqual(shown.totals, [75, 0, 10, 0, 0, 0, 0]);
  assert.equal(shown.total, 85);
  assert.equal(withRunning(week, undefined, started), week, "nothing runs");
  const lastWeek = { ...timer, running: { ...timer.running!, entry_date: "2026-10-30" } };
  assert.equal(withRunning(week, lastWeek, started), week, "it started in another week");
});
