// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { keptQuestion } from "./kept-question";

beforeEach(() => {
  const kept = new Map<string, string>();
  const storage = {
    getItem: (key: string) => kept.get(key) ?? null,
    setItem: (key: string, value: string) => kept.set(key, value),
  };
  Object.defineProperty(globalThis, "sessionStorage", { value: storage, configurable: true });
});

test("the question is still there after sign-in, which leads back to the bare address", () => {
  assert.equal(keptQuestion("?client_id=a&state=1"), "?client_id=a&state=1");
  assert.equal(keptQuestion(""), "?client_id=a&state=1");
});

test("the newest question counts", () => {
  keptQuestion("?client_id=a");
  assert.equal(keptQuestion("?client_id=b"), "?client_id=b");
});

test("without a question there is none", () => {
  assert.equal(keptQuestion(""), "");
});
