// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { personToday, setPersonTimeZone } from "./today";

// 22:00 in UTC, when it is already 01:00 on the next day in Riyadh.
const lateEvening = new Date(Date.UTC(2026, 11, 17, 22, 0));
const day = (date: Date) => [date.getFullYear(), date.getMonth() + 1, date.getDate(), date.getHours()];

afterEach(() => setPersonTimeZone(undefined));

test("a person in Riyadh is on the next day while UTC is still on the evening before", () => {
  setPersonTimeZone("Asia/Riyadh");
  assert.deepEqual(day(personToday(lateEvening)), [2026, 12, 18, 0]);
  setPersonTimeZone("UTC");
  assert.deepEqual(day(personToday(lateEvening)), [2026, 12, 17, 0]);
});

test("without a time zone, or with one the browser does not know, the device's day", () => {
  const device = [lateEvening.getFullYear(), lateEvening.getMonth() + 1, lateEvening.getDate(), 0];
  assert.deepEqual(day(personToday(lateEvening)), device);
  setPersonTimeZone("Mars/Olympus");
  assert.deepEqual(day(personToday(lateEvening)), device);
  setPersonTimeZone("");
  assert.deepEqual(day(personToday(lateEvening)), device);
});
