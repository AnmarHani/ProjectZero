// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TTimer, TTimerEntry, TWeek } from "@/projectzero/services/time.service";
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

const open: TTimerEntry = {
  id: "e1",
  item_id: item.id,
  user_id: "u1",
  entry_date: DAYS[0],
  minutes: 0,
  note: "",
  started_at: "2026-11-02T09:00:00Z",
  ended_at: null,
  paused_at: null,
  paused_seconds: 0,
  running: true,
  asks_time: false,
  can_change: true,
  can_stop: true,
  item,
};
const week: TWeek = {
  start: DAYS[0],
  days: DAYS,
  today: DAYS[2],
  rows: [
    { item, minutes: [30, 0, 0, 0, 0, 0, 0], total: 30, running: true },
    { item: null, minutes: [0, 0, 10, 0, 0, 0, 0], total: 10, running: true },
  ],
  totals: [30, 0, 10, 0, 0, 0, 0],
  total: 40,
};
const timers = (...entries: TTimerEntry[]): TTimer => ({
  running: entries.find((entry) => entry.running) ?? null,
  timers: entries,
  asks: [],
  can_log: true,
});
const now = Date.parse("2026-11-02T09:45:00Z");

test("active timers count on their start day and leave the original week unchanged", () => {
  const shown = withRunning(week, timers(open), now);
  assert.deepEqual(shown.rows[0].minutes, [75, 0, 0, 0, 0, 0, 0]);
  assert.equal(shown.rows[0].total, 75);
  assert.deepEqual(shown.totals, [75, 0, 10, 0, 0, 0, 0]);
  assert.equal(shown.total, 85);
  assert.equal(week.total, 40);
  assert.equal(withRunning(week, undefined, now), week, "nothing runs");
  assert.equal(
    withRunning(week, timers({ ...open, entry_date: "2026-10-30" }), now),
    week,
    "it started in another week"
  );
});

test("overlapping tasks count independently, including paused time on a prior day", () => {
  const other = { ...item, id: "i2", sequence_id: 5 };
  const withTwo = {
    ...week,
    rows: [...week.rows, { item: other, minutes: DAYS.map(() => 0), total: 0, running: true }],
  };
  const second = {
    ...open,
    id: "e2",
    item_id: other.id,
    item: other,
    entry_date: DAYS[1],
    started_at: "2026-11-03T09:00:00Z",
  };
  const sameStart = { ...open, id: second.id, item_id: other.id, item: other };
  const parallel = withRunning(withTwo, timers(open, sameStart), now);
  assert.equal(parallel.total, week.total + 2 * 45);
  assert.equal(parallel.rows[2].minutes[0], 45);
  const paused = { ...open, running: false, paused_at: "2026-11-02T09:50:00Z", paused_seconds: 300 };
  const shown = withRunning(withTwo, timers(paused, second), Date.parse("2026-11-03T10:00:00Z"));
  assert.deepEqual(shown.totals, [75, 60, 10, 0, 0, 0, 0]);
  assert.equal(shown.total, 145);
  assert.equal(shown.rows[2].total, 60);
  assert.equal(withRunning(withTwo, timers(paused), now).total, 85);
});

test("multiple hidden timers share a single anonymous row and stale entries do not inflate totals", () => {
  const hidden = { ...open, id: "e3", item_id: "hidden", item: null };
  const other = { ...hidden, id: "e4", item_id: "unknown", paused_seconds: 600 };
  const shown = withRunning(week, timers(open, hidden, other), now);
  assert.deepEqual(shown.rows[1].minutes, [80, 0, 10, 0, 0, 0, 0]);
  assert.equal(shown.rows[1].item, null);
  assert.equal(shown.total, 165);
  const stopped = structuredClone(week);
  for (const row of stopped.rows) row.running = false;
  assert.equal(withRunning(stopped, timers(open, hidden), now).total, 40);
});
