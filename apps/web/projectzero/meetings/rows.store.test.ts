// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { mock, test } from "node:test";
import type { TMeeting } from "@/projectzero/services/meetings.service";
import { MeetingRowsStore } from "./rows.store";

const soon = () => new Promise((resolve) => setTimeout(resolve, 70));

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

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

test("a slow first metadata response cannot hide the first meeting saved in the meantime", async () => {
  const { read } = setUp();
  const metadata = deferred<{ type_id: string; in_use: boolean }>();
  const store = new MeetingRowsStore({ meta: () => metadata.promise, read });
  store.askWhetherInUse();
  store.saved(meetingOf("m1"));
  metadata.resolve({ type_id: "t", in_use: false });
  await soon();
  assert.equal(store.hasMeetings, true);
  assert.equal(store.meetingOf("m1")?.item_id, "m1");
});

test("a late list response cannot undo a save or restore a revoked meeting link", async () => {
  const { meta } = setUp();
  const pending = deferred<{ meetings: Record<string, TMeeting> }>();
  const started = deferred<void>();
  const store = new MeetingRowsStore({
    meta,
    read: () => {
      started.resolve();
      return pending.promise;
    },
  });
  store.want("m1");
  store.want("m2");
  store.want("m3");
  await started.promise;
  store.saved({ ...meetingOf("m1"), place: "New room" });
  store.forget("m2");
  pending.resolve({ meetings: { m1: meetingOf("m1"), m2: meetingOf("m2"), m3: meetingOf("m3") } });
  await soon();
  assert.equal(store.meetingOf("m1")?.place, "New room");
  assert.equal(store.meetingOf("m2"), undefined);
  assert.equal(store.meetingOf("m3")?.item_id, "m3");
});

test("forget removes saved details immediately and permits a fresh read", async () => {
  const { store, read } = setUp();
  store.saved(meetingOf("m1"));
  store.forget("m1");
  assert.equal(store.meetingOf("m1"), undefined);
  store.want("m1");
  await soon();
  assert.equal(read.mock.callCount(), 1);
  assert.equal(store.meetingOf("m1")?.item_id, "m1");
});
