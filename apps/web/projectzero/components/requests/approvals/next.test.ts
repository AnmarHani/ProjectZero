// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { nextAfter } from "./next";

const list = (ids: string) => [...ids].map((id) => ({ id }));
const ROWS = list("abc");

test("the next one, after the first and after a middle one", () => {
  assert.equal(nextAfter(ROWS, "a")?.id, "b");
  assert.equal(nextAfter(ROWS, "b")?.id, "c");
});

test("after the last one, the first that was passed over", () => assert.equal(nextAfter(ROWS, "c")?.id, "a"));

test("nothing after the only one", () => {
  assert.equal(nextAfter(list("a"), "a"), undefined);
  assert.equal(nextAfter(ROWS, "b", []), undefined);
});

test("a list that changed meanwhile", () => {
  // Somebody else decided the next one.
  assert.equal(nextAfter(ROWS, "a", list("c"))?.id, "c");
  // Only new ones are left.
  assert.equal(nextAfter(ROWS, "c", list("xy"))?.id, "x");
  // The same request waits again, for the next step: not in front of a finger that has just pressed "Approve".
  assert.equal(nextAfter(ROWS, "b", list("ab"))?.id, "a");
  assert.equal(nextAfter(list("a"), "a", list("a")), undefined);
});

test("one that was opened by its address and is not in the list", () => assert.equal(nextAfter(ROWS, "z")?.id, "a"));
