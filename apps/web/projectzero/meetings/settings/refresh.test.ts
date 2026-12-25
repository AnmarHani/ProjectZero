// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { nextReadState } from "./refresh";

test("a queued sync is only complete after the worker has written a new result", () => {
  assert.equal(nextReadState(undefined, undefined, 2000), "waiting");
  assert.equal(nextReadState(undefined, "first", 2000), "complete");
  assert.equal(nextReadState("first", "first", 59_999), "waiting");
  assert.equal(nextReadState("first", "first", 60_000), "delayed");
  assert.equal(nextReadState("first", "second", 61_000), "complete");
});
