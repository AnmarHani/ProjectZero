// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { MadeFromStore } from "./made-from.store";

test("mounting 201 traces sends two batches and missing entries have no line", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const calls: number[] = [];
  const store = new MadeFromStore(async (batch) => {
    calls.push(Object.values(batch).flat().length);
    return { made: {} };
  });
  const asked = Array.from({ length: 201 }, (_, i) => store.read(i % 2 === 0 ? "project" : "cycle", String(i)));
  t.mock.timers.tick(49);
  assert.equal(calls.length, 0);
  t.mock.timers.tick(1);
  assert.deepEqual(calls, [200, 1]);
  assert.ok((await Promise.all(asked)).every((value) => value === null));
});

test("sign-out drops pending and in-flight traces", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const store = new MadeFromStore(async () => ({
    made: { a: { template: null, version: 1, by: null, at: "2027-01-01" } },
  }));
  const first = store.read("work_item", "a");
  t.mock.timers.tick(50);
  const second = store.read("work_item", "b");
  store.reset();
  assert.equal(await first, null);
  assert.equal(await second, null);
});
