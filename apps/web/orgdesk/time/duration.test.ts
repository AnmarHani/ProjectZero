// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { durationKey, elapsed, minutesFrom, parts, todayIn } from "./duration";

test("a duration is said in hours and minutes", () => {
  assert.deepEqual(parts(125), { hours: 2, minutes: 5 });
  assert.deepEqual(durationKey(125), ["od-time:duration.hours_minutes", { hours: 2, minutes: 5 }]);
  assert.deepEqual(durationKey(120), ["od-time:duration.hours", { hours: 2, minutes: 0 }]);
  assert.deepEqual(durationKey(5), ["od-time:duration.minutes", { hours: 0, minutes: 5 }]);
  assert.deepEqual(durationKey(0), ["od-time:duration.minutes", { hours: 0, minutes: 0 }]);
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

test("a timer counts whole minutes", () => {
  const start = "2026-12-18T10:00:00Z";
  const at = new Date(start).getTime();
  assert.equal(elapsed(start, at + 89_000), 1);
  assert.equal(elapsed(start, at + 3_600_000), 60);
  assert.equal(elapsed(start, at - 5_000), 0);
});

test("today is the day where the person is", () => {
  const moment = new Date("2026-12-18T22:30:00Z");
  assert.equal(todayIn("Asia/Riyadh", moment), "2026-12-19");
  assert.equal(todayIn("America/New_York", moment), "2026-12-18");
  assert.equal(todayIn("Not/AZone", moment), "2026-12-18");
});
