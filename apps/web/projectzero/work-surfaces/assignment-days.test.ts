// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { momentAt, nextDay, wallClock } from "../fields/time";
import type { MeetingRow } from "../calendar/calendar.service";
import { assignmentDays, assignmentRange, collectAssignments } from "./assignment-days";

const meeting: MeetingRow = {
  id: "a",
  title: "Review",
  place: "",
  join_url: "",
  hosting: true,
  attending: false,
  host: null,
  attendees: [],
  shared_by: ["b"],
  source: "manual",
  cancelled: false,
  can_edit: false,
  item_key: null,
  starts_at: "2026-05-12T20:30:00Z",
  ends_at: "2026-05-12T21:30:00Z",
};
const opened = {
  id: "a",
  number: "OPS-14",
  title: "Equipment",
  target_date: null,
  start_date: null,
  opened_at: "2026-05-12T21:15:00Z",
};
const zone = "Asia/Riyadh";
test("Calendar requests include the final day and respect a change of daylight saving", () => {
  const range = assignmentRange("2026-03-08", "2026-03-08", "America/New_York");
  assert.equal(Date.parse(range.end) - Date.parse(range.start), 23 * 3600000);
});
test("A midnight crossing appears on both days, with no cancelled or repeated memberships", async () => {
  const data = await collectAssignments(async (page) => ({
    meetings: [meeting, { ...meeting, id: "b", cancelled: true }],
    requests: [opened],
    has_more: page === 1,
  }));
  const days = assignmentDays(data, "2026-05-12", "2026-05-13", zone);
  assert.deepEqual(days.get("2026-05-12"), { meetings: [meeting], requests: [] });
  assert.deepEqual(days.get("2026-05-13"), { meetings: [meeting], requests: [opened] });
});
test("Meetings ending at midnight exclude the next day and a due date wins over opening date", () => {
  const days = assignmentDays(
    {
      meetings: [{ ...meeting, ends_at: "2026-05-12T21:00:00Z" }],
      requests: [{ ...opened, target_date: "2026-05-12" }],
    },
    "2026-05-12",
    "2026-05-13",
    zone
  );
  assert.equal(days.size, 1);
  assert.equal(days.get("2026-05-12")?.requests.length, 1);
});
test("A later access failure never publishes the earlier pages", async () => {
  await assert.rejects(
    collectAssignments(async (page) => {
      if (page === 2) throw new Error("unavailable");
      return { meetings: [meeting], requests: [], has_more: true };
    }),
    /unavailable/
  );
});

test("Your work rolls over at the person's midnight even when the device is still on yesterday", () => {
  const before = wallClock(new Date("2026-12-31T20:59:59Z"), zone)[0];
  assert.equal(before, "2026-12-31");
  const midnight = new Date(momentAt(nextDay(before), "00:00", zone));
  assert.equal(midnight.toISOString(), "2026-12-31T21:00:00.000Z");
  assert.equal(wallClock(midnight, zone)[0], "2027-01-01");
  const autumn = assignmentRange("2026-11-01", "2026-11-01", "America/New_York");
  assert.equal(Date.parse(autumn.end) - Date.parse(autumn.start), 25 * 3600000);
});
