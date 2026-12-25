/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TMeeting } from "../services/meetings.service";
import { draftOf, editOf, inputOf, hasProblems, problemsOf } from "./draft";
import { canEditMeeting, detailKey, meetingEnd, panelKey, readMeeting } from "./panel";
import { clockText, momentText } from "./times";
import { isJoinLink } from "./web-address";

const meeting: TMeeting = {
  item_id: "item",
  starts_at: "2027-01-10T20:30:00Z",
  ends_at: "2027-01-10T21:30:00Z",
  place_kind: "physical",
  place: "Room 4",
  join_url: "",
  join_state: "",
  hosts: [],
  people: [
    { name: "Omar", user_id: "member" },
    {
      name: "Lina",
      kind: "invitee",
      email: "lina@example.org",
      user_id: null,
      answers: [{ question: "Topic", answer: "Prices" }],
    },
  ],
  more_people: 0,
  moved: null,
  cancelled: null,
  emptied: "",
  source: "calendly",
  can_edit: true,
  set_in_calendly: false,
};

test("each reader and item has its own panel and detail cache", () => {
  const item = { workspaceSlug: "org", projectId: "project", issueId: "item" };
  const key = panelKey("first", item);
  assert.equal(panelKey("first", { ...item }), key);
  assert.notEqual(panelKey("second", item), key);
  assert.notEqual(panelKey("first", { ...item, issueId: "other" }), key);
  assert.notEqual(panelKey("first", { ...item, projectId: "another" }), key);
  assert.notEqual(panelKey("first", { ...item, workspaceSlug: "different" }), key);
});

test("a disabled item, a lost permission, a missing meeting or Calendly immediately stops editing", () => {
  assert.equal(canEditMeeting(meeting, false), true);
  assert.equal(canEditMeeting(meeting, true), false);
  assert.equal(canEditMeeting({ ...meeting, can_edit: false }, false), false);
  assert.equal(canEditMeeting({ ...meeting, set_in_calendly: true }, false), false);
  assert.equal(canEditMeeting(null, false), false);
});

const refuse = (code: string) => async () => {
  throw { code };
};

test("the first local save enables reads even with a cached negative metadata answer", () => {
  assert.equal(detailKey("scope", undefined, false), null);
  assert.equal(detailKey("scope", false, false), null);
  assert.equal(detailKey("scope", false, true), "scope");
  assert.equal(detailKey("scope", true, false), "scope");
});

test("an omitted or closed item clears the detail while a network failure is retryable", async () => {
  const read = async () => ({ meetings: { item: meeting } });
  assert.equal(await readMeeting("item", read), meeting);
  assert.equal(await readMeeting("other", read), null);
  assert.equal(await readMeeting("item", refuse("forbidden")), null);
  assert.equal(await readMeeting("item", refuse("not_found")), null);
  await assert.rejects(readMeeting("item", refuse("network")), { code: "network" });
});

test("changing a room leaves imported accounts and answers with the server", () => {
  const original = draftOf(meeting);
  assert.equal(original.people[0].email, "");
  assert.equal(hasProblems(problemsOf(original)), false);
  const edit = editOf({ ...original, place: " Room 5 " }, original);
  assert.ok(edit);
  assert.deepEqual(edit, { place: "Room 5" });
  assert.deepEqual(editOf({ ...original, place: "" }, original), { place: "" });
  assert.deepEqual(editOf(original, original), {});
  assert.deepEqual(editOf({ ...original, people: [] }, original)?.people, []);
  const changed = { ...original, people: [{ ...original.people[0], email: "omar@example.org" }] };
  assert.deepEqual(editOf(changed, original)?.people, [{ name: "Omar", email: "omar@example.org" }]);
  assert.equal(inputOf(original)?.people.length, 2);
  assert.equal(editOf({ ...original, ends_at: null }, original), null);
});

test("a meeting Join action uses an absolute HTTPS address", () => {
  assert.equal(isJoinLink("https://meet.example.org/room?id=4"), true);
  for (const bad of ["https://", "http://example.org/meeting", "javascript:alert(1)", "//example.org", ""]) {
    assert.equal(isJoinLink(bad), false);
  }
});

test("repeat the end date only across midnight in the reader's zone, using Western digits", () => {
  for (const locale of ["en", "ar"]) {
    const end = meetingEnd(meeting, locale, "UTC");
    assert.equal(end, clockText(meeting.ends_at, locale, "UTC"));
    const nextDay = meetingEnd(meeting, locale, "Asia/Riyadh");
    assert.equal(nextDay, momentText(meeting.ends_at, locale, "Asia/Riyadh"));
    assert.match(nextDay, /11/);
    assert.doesNotMatch(end + nextDay, /[٠-٩]/);
  }
});
