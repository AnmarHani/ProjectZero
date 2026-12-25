// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import test from "node:test";
import { at, dayName, remindOn, timesLeft, weekFrom } from "./schedule";

const now = new Date(2026, 11, 17, 14, 10);
const today = new Date(2026, 11, 17);
const tomorrow = new Date(2026, 11, 18);

test("a reminder starts at nine, or at the next half hour of today", () => {
  assert.deepEqual(remindOn(tomorrow, null, now), at(tomorrow, 9 * 60));
  assert.deepEqual(remindOn(today, null, now), at(today, 14 * 60 + 30));
});

test("another day keeps the time", () => {
  assert.deepEqual(remindOn(tomorrow, at(today, 16 * 60), now), at(tomorrow, 16 * 60));
});

test("a day without a half hour left has no reminder", () => {
  const late = new Date(2026, 11, 17, 23, 45);
  assert.equal(timesLeft(today, late).length, 0);
  assert.equal(remindOn(today, null, late), undefined);
});

test("the week starts where the person has set it", () => {
  // In a profile 0 is Sunday. In a rule 0 is Monday.
  assert.deepEqual(weekFrom(0), [6, 0, 1, 2, 3, 4, 5]);
  assert.deepEqual(weekFrom(1), [0, 1, 2, 3, 4, 5, 6]);
  assert.equal(dayName(weekFrom(0)[0], "en", "long"), "Sunday");
});
