// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TProjectZeroNotice } from "@plane/types";
import { askAgainWhenLeft, readWhenOpened } from "./reading";

const news: TProjectZeroNotice = { kind: "request.progress", title: "IT-1: Open", text: "", open: null };
const asks: TProjectZeroNotice = { ...news, kind: "request.approval_needed", until_done: true };
const READ = "2026-12-24T10:00:00Z";

test("an ordinary notice is read once it is opened", () => {
  assert.equal(readWhenOpened(news, null), true);
  assert.equal(readWhenOpened(news, READ), false, "it is read already");
  assert.equal(askAgainWhenLeft(news, null), false);
});

test("a notice that asks for something stays unread until the server sees it done", () => {
  assert.equal(readWhenOpened(asks, null), false);
  assert.equal(askAgainWhenLeft(asks, null), true);
  assert.equal(askAgainWhenLeft(asks, READ), false, "marked read by hand, or done");
});
