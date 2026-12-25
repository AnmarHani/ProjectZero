// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { checkLater } from "./check-later";
import type { TCheck } from "./formula.service";

test("one request per pause and no result from an earlier check after new input", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let finish!: (value: TCheck) => void;
  const pending = new Promise<TCheck>((resolve) => {
    finish = resolve;
  });
  const answer = { ok: true, errors: [], result_type: "number", sample_result: null };
  const check = t.mock.fn(() => pending);
  const receive = t.mock.fn();
  const waiting = t.mock.fn();
  const failed = t.mock.fn();
  const start = () => checkLater(check, receive, failed, waiting);
  const cancel = start();
  t.mock.timers.tick(399);
  cancel();
  const second = start();
  t.mock.timers.tick(400);
  assert.equal(check.mock.callCount(), 1);
  second();
  start();
  finish(answer);
  await pending;
  assert.equal(receive.mock.callCount(), 0);
  t.mock.timers.tick(400);
  await pending;
  assert.equal(receive.mock.callCount(), 1);
  assert.equal(check.mock.callCount(), 2);
  t.mock.timers.tick(1500);
  assert.equal(waiting.mock.callCount(), 0);
  assert.equal(failed.mock.callCount(), 0);
});
