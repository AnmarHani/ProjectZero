// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { filterMeetings, monthRange, peopleFor, schedule, sharedCalendars } from "./agenda";
import type { CalendarData, MeetingRow } from "./calendar.service";
import { defaultStart, editable, instant, localInput, shiftEnd, validLink } from "./editor";

const sam = { id: "s", name: "Sam" };
const maya = { id: "m", name: "مايا" };
const base: MeetingRow = {
  id: "daily",
  title: "Design review",
  host: sam,
  attendees: [maya, { id: null, name: "Pat" }],
  starts_at: "2026-12-17T20:30:00Z",
  ends_at: "2026-12-17T21:30:00Z",
  place: "Studio",
  join_url: "",
  hosting: false,
  attending: true,
  shared_by: ["s"],
  can_edit: false,
  cancelled: false,
  item_key: null,
  source: "manual",
};
const mine: MeetingRow = {
  ...base,
  id: "mine",
  host: maya,
  attendees: [sam],
  hosting: true,
  attending: false,
  shared_by: [],
  can_edit: true,
};
const data: CalendarData = { results: [base, mine], shared_by: [sam], shared_with: [] };

test("roles overlap without adding a duplicate meeting to All; search matches multiple terms", () => {
  assert.deepEqual(filterMeetings(data, "all", "  review  stUdio ", null), [base, mine]);
  assert.deepEqual(filterMeetings(data, "attending", "PAT", null), [base]);
  assert.deepEqual(filterMeetings(data, "hosting", "مايا", null), [mine]);
  assert.deepEqual(filterMeetings(data, "shared", "sam", sam.id), [base]);
  assert.deepEqual(filterMeetings(data, "shared", "!", null), []);
  assert.deepEqual(filterMeetings(data, "all", "", null), [base, mine]);
});

test("a person in the attendee list does not grant access to their calendar", () => {
  assert.deepEqual(peopleFor(data, "shared"), [sam]);
  assert.deepEqual(peopleFor(data, "all"), [sam, maya]);
  assert.deepEqual(filterMeetings(data, "shared", "", maya.id), []);
  assert.deepEqual(filterMeetings(data, "all", "", maya.id), [base, mine]);
  const revoked = { ...data, results: [{ ...base, shared_by: [] }], shared_by: [] };
  assert.deepEqual(filterMeetings(revoked, "shared", "", null), []);
  assert.deepEqual(peopleFor(revoked, "shared"), []);
});

test("a month begins and ends at midnight in the reader's zone", () => {
  const month = monthRange("2026-12", "ar", "Asia/Riyadh", 6);
  assert.equal(month.start, "2026-11-30T21:00:00.000Z");
  assert.equal(month.end, "2026-12-31T21:00:00.000Z");
  assert.equal(month.days.length, 31);
  assert.equal(month.offset, 3);
  assert.equal(month.next, "2027-01");
  assert.equal(monthRange("2024-02", "en", "America/New_York", 0).days.length, 29);
});

test("split overnight appointments at the reader's midnight, excluding canceled minutes", () => {
  const month = monthRange("2026-12", "en", "Asia/Riyadh", 0);
  const days = schedule(month, [
    base,
    { ...mine, ends_at: "2026-12-17T21:00:00Z" },
    { ...base, id: "off", cancelled: true },
  ]);
  assert.equal(days[16].minutes, 60);
  assert.equal(days[17].minutes, 30);
  assert.equal(days[17].meetings.length, 2);
  assert.equal(days[18].meetings.length, 0);
  assert.equal(
    schedule(month, []).every((day) => day.minutes === 0),
    true
  );
});

test("new meetings default to the next half hour in the reader's zone", () => {
  const now = new Date("2026-12-17T10:03:00Z");
  assert.equal(defaultStart("2026-12-17", "Asia/Riyadh", now), "2026-12-17T13:30");
  assert.equal(defaultStart("2026-12-18", "Asia/Riyadh", now), "2026-12-18T09:00");
  assert.equal(instant("2026-13-01T00:03", "UTC"), null);
});

test("clock edits retain duration and respect skipped and repeated hours", () => {
  const zone = "America/New_York";
  assert.equal(instant("2026-03-08T02:30", zone), null);
  assert.equal(instant("", zone), null);
  assert.equal(shiftEnd("2026-03-08T00:00", "2026-03-08T00:45", "2026-03-08T01:30", zone), "2026-03-08T03:15");
  const second = "2026-11-01T06:30:00Z";
  assert.equal(localInput(second, zone), "2026-11-01T01:30");
  assert.equal(instant("2026-11-01T01:30", zone, second), second);
});

test("only authorized manual personal hosts edit, and join links must be web addresses", () => {
  assert.equal(editable(mine), true);
  assert.equal(editable({ ...mine, can_edit: false }), false);
  assert.equal(editable({ ...mine, hosting: false }), false);
  assert.equal(editable({ ...mine, source: "calendly" }), false);
  assert.equal(editable({ ...mine, item_key: "TEAM-1" }), false);
  assert.equal(validLink("https://example.org/room"), true);
  assert.equal(validLink(""), true);
  assert.equal(validLink("javascript:alert(1)"), false);
  assert.equal(validLink("https://"), false);
});

test("compare each direct calendar once, including people with no meetings and omitting missing counts", () => {
  const month = monthRange("2026-12", "en", "Asia/Riyadh", 0);
  const lee = { id: "l", name: "Lee" };
  const pat = { id: "p", name: "Pat" };
  const appointment = { ...base, shared_by: [sam.id, maya.id, sam.id, pat.id] };
  const shared: CalendarData = {
    results: [appointment, mine],
    shared_by: [maya, sam, lee],
    shared_with: [pat],
    open_tasks: { s: 0, m: 7, p: 9 },
  };
  assert.deepEqual(sharedCalendars(month, shared), [
    { ...maya, minutes: 60, openTasks: 7 },
    { ...sam, minutes: 60, openTasks: 0 },
    { ...lee, minutes: 0, openTasks: undefined },
  ]);
  assert.deepEqual(filterMeetings(shared, "shared", "", null), [appointment]);
  assert.deepEqual(filterMeetings(shared, "shared", "", maya.id), [appointment]);
  assert.deepEqual(filterMeetings(shared, "shared", "", pat.id), []);
});

test("clip scheduled minutes to the reader's month and keep overlapping appointments distinct", () => {
  const month = monthRange("2026-12", "ar", "Asia/Riyadh", 6);
  const crossing = { ...base, id: "start", starts_at: "2026-11-30T20:30:00Z", ends_at: "2026-11-30T21:10:00Z" };
  const results = [
    crossing,
    { ...base, id: "end", starts_at: "2026-12-31T20:40:00Z", ends_at: "2026-12-31T21:30:00Z" },
    { ...crossing, id: "before", ends_at: month.start },
    { ...base, id: "after", starts_at: month.end, ends_at: "2026-12-31T21:30:00Z" },
    { ...base, id: "cancelled", cancelled: true },
    base,
    { ...base, id: "overlap" },
  ];
  const [owner] = sharedCalendars(month, { ...data, results });
  assert.equal(owner.minutes, 10 + 20 + 60 + 60);
  assert.equal(
    owner.minutes,
    schedule(month, results).reduce((total, day) => total + day.minutes, 0)
  );
});

test("search and selection narrow the agenda without changing the owner's month", () => {
  const month = monthRange("2026-12", "en", "UTC", 0);
  const shared = {
    ...data,
    shared_by: [sam, maya],
    results: [base, { ...base, id: "lunch", title: "Team lunch", shared_by: [sam.id, maya.id] }],
  };
  const filtered = filterMeetings(shared, "shared", "review", sam.id);
  assert.deepEqual(filtered, [base]);
  assert.deepEqual(
    sharedCalendars(month, shared).map((owner) => owner.minutes),
    [120, 60]
  );
});

test("revoking access removes the owner and totals even if the viewer still attends the meeting", () => {
  const month = monthRange("2026-12", "en", "UTC", 0);
  const revoked = { ...data, shared_by: [], open_tasks: { s: 42 } };
  assert.deepEqual(sharedCalendars(month, revoked), []);
  assert.deepEqual(filterMeetings(revoked, "shared", "", null), []);
  assert.deepEqual(filterMeetings(revoked, "attending", "", null), [base]);
});
