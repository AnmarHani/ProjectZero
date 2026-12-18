// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { mock, test } from "node:test";
import type { TMeeting } from "@/orgdesk/services/meetings.service";
import { MeetingRowsStore } from "./rows.store";

const soon = () => new Promise((resolve) => setTimeout(resolve, 70));

const meetingOf = (id: string) => ({ item_id: id, starts_at: "2027-01-19T07:00:00Z" }) as TMeeting;

const setUp = (inUse = true) => {
  const meta = mock.fn(async () => ({ type_id: "t", in_use: inUse }));
  const read = mock.fn(async (ids: string[]) => ({
    meetings: Object.fromEntries(ids.filter((id) => id.startsWith("m")).map((id) => [id, meetingOf(id)])),
  }));
  return { store: new MeetingRowsStore({ meta, read }), meta, read };
};

test("the rows of a screen are read together, and only Meetings have one", async () => {
  const { store, meta, read } = setUp();
  for (let row = 0; row < 250; row++) store.want(`m${row}`);
  store.want("task");
  await soon();
  assert.equal(meta.mock.callCount(), 1);
  assert.equal(store.hasMeetings, true);
  assert.deepEqual(
    read.mock.calls.map(({ arguments: [ids] }) => ids.length),
    [200, 51]
  );
  assert.equal(store.meetingOf("m0")?.item_id, "m0");
  assert.equal(store.meetingOf("task"), undefined);

  store.want("m0");
  await soon();
  assert.equal(read.mock.callCount(), 2);
});

test("nothing is read where the reader has no Meetings, until one is saved here", async () => {
  const { store, read } = setUp(false);
  store.want("m1");
  await soon();
  assert.equal(read.mock.callCount(), 0);
  assert.equal(store.meetingOf("m1"), undefined);
  assert.equal(store.hasMeetings, false);

  store.saved(meetingOf("m2"));
  assert.equal(store.hasMeetings, true);
  assert.equal(store.meetingOf("m2")?.item_id, "m2");
  store.want("m3");
  await soon();
  assert.deepEqual(read.mock.calls[0].arguments, [["m3"]]);
});
