// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { setImmediate } from "node:timers/promises";
import { test } from "node:test";
import type { TRun } from "../../services/template.service";
import { TemplateRunsStore } from "./run.store";

test("views share a 2s poll through a transient failure and stop after the final 80-item result", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let calls = 0;
  const store = new TemplateRunsStore(async (id) => {
    assert.equal(id, "batch");
    calls++;
    if (calls === 1) throw new Error("temporarily unavailable");
    return { id, total: 80, done: calls === 2 ? 40 : 80, state: calls === 2 ? "running" : "done" } as TRun;
  });
  const seen: (number | null)[] = [];
  const other: (number | null)[] = [];
  store.watch("batch", (result) => seen.push(result?.done ?? null));
  const close = store.watch("batch", (result) => other.push(result?.done ?? null));
  t.mock.timers.tick(1999);
  assert.equal(calls, 0);
  t.mock.timers.tick(1);
  await setImmediate();
  close();
  t.mock.timers.tick(2000);
  await setImmediate();
  t.mock.timers.tick(2000);
  await setImmediate();
  t.mock.timers.tick(10000);
  assert.equal(calls, 3);
  assert.deepEqual(seen, [null, 40, 80]);
  assert.deepEqual(other, [null]);
});

test("closing the last view or signing out drops a pending response and all timers", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let calls = 0;
  const store = new TemplateRunsStore(async () => {
    calls++;
    return { state: "running" } as TRun;
  });
  let deliveries = 0;
  const close = store.watch("a", () => deliveries++);
  t.mock.timers.tick(2000);
  close();
  store.watch("b", () => deliveries++);
  store.reset();
  await setImmediate();
  t.mock.timers.tick(10000);
  assert.equal(calls, 1);
  assert.equal(deliveries, 0);
});
