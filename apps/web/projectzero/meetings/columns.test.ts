// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { IIssueDisplayProperties } from "@plane/types";
import { isMeetingColumn, MEETING_COLUMN, withMeetingColumn } from "./columns";

const columns: (keyof IIssueDisplayProperties)[] = ["state", "start_date", "due_date", "labels"];

test("the column comes right after Due date when the reader has Meetings", () => {
  assert.deepEqual(withMeetingColumn(columns, { due_date: true }, true), [
    "state",
    "start_date",
    "due_date",
    MEETING_COLUMN,
    "labels",
  ]);
  assert.equal(isMeetingColumn(MEETING_COLUMN), true);
  assert.equal(isMeetingColumn("due_date"), false);
});

test("no column without Meetings, with Due date hidden, or without Due date in the list", () => {
  assert.deepEqual(withMeetingColumn(columns, { due_date: true }, false), columns);
  assert.deepEqual(withMeetingColumn(columns, { due_date: false }, true), columns);
  assert.deepEqual(withMeetingColumn(columns, undefined, true), columns);
  assert.deepEqual(withMeetingColumn(["state", "labels"], { due_date: true }, true), ["state", "labels"]);
});
