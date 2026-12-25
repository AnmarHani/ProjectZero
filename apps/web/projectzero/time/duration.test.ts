// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import {
  activeMinutes,
  activeSeconds,
  durationKey,
  isOpenTimer,
  timerClock,
  minutesFrom,
  parts,
  todayIn,
} from "./duration";

test("a duration is said in hours and minutes", () => {
  assert.deepEqual(parts(125), { hours: 2, minutes: 5 });
  assert.deepEqual(durationKey(125), ["pz-time:duration.hours_minutes", { hours: 2, minutes: 5 }]);
  assert.deepEqual(durationKey(120), ["pz-time:duration.hours", { hours: 2, minutes: 0 }]);
  assert.deepEqual(durationKey(5), ["pz-time:duration.minutes", { hours: 0, minutes: 5 }]);
  assert.deepEqual(durationKey(0), ["pz-time:duration.minutes", { hours: 0, minutes: 0 }]);
});

test("the two boxes give minutes", () => {
  assert.equal(minutesFrom("1", "30"), 90);
  assert.equal(minutesFrom("", "45"), 45);
  assert.equal(minutesFrom(" 2 ", ""), 120);
  assert.equal(minutesFrom("", ""), 0);
  assert.equal(minutesFrom("1.5", ""), null);
  assert.equal(minutesFrom("-1", ""), null);
  assert.equal(minutesFrom("a", "5"), null);
});

const start = "2026-12-18T10:00:00Z";
const timer = { started_at: start, ended_at: null, paused_seconds: 0, paused_at: null };
const at = Date.parse(start);

test("a timer counts whole minutes with a live clock up to the active limit", () => {
  assert.equal(activeMinutes(timer, at + 89_000), 1);
  assert.equal(activeMinutes(timer, at + 3_600_000), 60);
  assert.equal(activeMinutes(timer, at - 5_000), 0);
  assert.equal(timerClock(timer, at + 3_665_000), "01:01:05");
  assert.equal(timerClock(timer, at + 24 * 3600_000), "12:00:00");
});

test("pauses freeze the display, and resuming deducts all earlier pauses", () => {
  const paused = { ...timer, paused_at: "2026-12-18T10:02:00.500Z", paused_seconds: 60.5 };
  assert.equal(timerClock(paused, at + 86_400_000), "00:01:00");
  assert.equal(activeSeconds({ ...timer, paused_seconds: 120.5 }, at + 181_000), 60);
  assert.equal(activeSeconds({ ...timer, paused_seconds: 120.5 }, at + 181_500), 61);
  assert.equal(timerClock({ ...timer, paused_seconds: 23 * 3600 }, at + 24 * 3600_000), "01:00:00");
});

test("only stopped and manual entries can be edited as recorded minutes", () => {
  assert.ok(isOpenTimer(timer));
  const paused = { ...timer, paused_at: start };
  assert.ok(isOpenTimer(paused));
  assert.ok(!isOpenTimer({ ...timer, ended_at: start }));
  assert.ok(!isOpenTimer({ ...timer, started_at: null }));
});

test("today is the day where the person is", () => {
  const moment = new Date("2026-12-18T22:30:00Z");
  assert.equal(todayIn("Asia/Riyadh", moment), "2026-12-19");
  assert.equal(todayIn("America/New_York", moment), "2026-12-18");
  assert.equal(todayIn("Not/AZone", moment), "2026-12-18");
});
