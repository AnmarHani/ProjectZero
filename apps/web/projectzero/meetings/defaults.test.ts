// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { wallClock } from "../fields/time";
import { meetingDefaults } from "./defaults";
import { withStart } from "./draft";
import { clockRangeText } from "./times";

const zone = "Asia/Riyadh";
const wall = (iso: string | null) => wallClock(new Date(iso!), zone).join(" ");

test("a new meeting starts at the next half hour in the reader's time zone", () => {
  const draft = meetingDefaults(new Date("2027-01-07T07:07Z"), zone);
  assert.equal(wall(draft.starts_at), "2027-01-07 10:30");
  assert.equal(wall(draft.ends_at), "2027-01-07 11:00");
});

test("rounding a late start crosses midnight unless a calendar day was selected", () => {
  const now = new Date("2027-01-07T20:50Z");
  const draft = meetingDefaults(now, zone);
  assert.equal(wall(draft.starts_at), "2027-01-08 00:00");
  assert.equal(wall(draft.ends_at), "2027-01-08 00:30");

  const onCalendar = meetingDefaults(now, zone, "2027-01-30");
  assert.equal(wall(onCalendar.starts_at), "2027-01-30 00:00");
  assert.equal(wall(onCalendar.ends_at), "2027-01-30 00:30");
});

test("moving the start moves an automatic end and leaves an edited end", () => {
  const draft = meetingDefaults(new Date("2027-01-07T07:07Z"), zone);
  const starts_at = "2027-01-07T08:00Z";
  assert.equal(wall(withStart(draft, starts_at).ends_at!), "2027-01-07 11:30");
  assert.deepEqual(withStart(draft, starts_at, true), { starts_at });
});

test("the times of a meeting say the half of the day once, with Western digits in Arabic", () => {
  const range = (locale: string) => clockRangeText("2027-01-07T11:00Z", "2027-01-07T11:45Z", locale, zone);
  assert.match(range("en"), /^2:00\s–\s2:45\sPM$/);
  assert.match(range("ar"), /2:00.*2:45\sم/);
});
