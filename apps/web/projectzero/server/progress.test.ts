// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TUpdate } from "@/projectzero/services/server.service";
import { followed, isOver, stepLines } from "./progress";

const update: TUpdate = {
  id: "a",
  version: "1.1.0",
  from: "1.0.0",
  state: "running",
  step: "backup",
  at: "2026-12-25T10:00:00Z",
  message: "",
};
const answer = { version: "1.0.0", updater: "here" as const, update };

test("it follows the update that was started", () => {
  const later = { ...update, step: "migrate" as const };
  assert.equal(followed(update, { ...answer, update: later }), later);
  assert.equal(followed(update, { ...answer, update: null }), update);
  assert.equal(followed(update, { ...answer, update: { ...update, id: "older", state: "done" } }), update);
});

test("the new version that answers is the end, whatever the status says", () => {
  assert.equal(followed(update, { ...answer, version: "1.1.0", update: null }).state, "done");
});

test("each step says how far it is", () => {
  const states = (more: Partial<TUpdate>) => stepLines({ ...update, ...more }).map(({ state }) => state);
  assert.deepEqual(states({}), ["done", "done", "done", "now", "later", "later", "later"]);
  assert.deepEqual(new Set(states({ state: "waiting", step: null })), new Set(["later"]));
  assert.deepEqual(new Set(states({ state: "done" })), new Set(["done"]));
});

test("only waiting and running go on", () => {
  const over = (["waiting", "running", "done", "failed", "rolled_back"] as const).map((state) =>
    isOver({ ...update, state })
  );
  assert.deepEqual(over, [false, false, true, true, true]);
});
