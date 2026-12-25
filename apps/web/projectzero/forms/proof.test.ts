// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { test } from "node:test";
import { sha256, solve } from "./proof";

const right = (text: string) => createHash("sha256").update(text).digest("hex");

test("the hash is the one that everybody has", () => {
  for (const length of [0, 1, 3, 31, 55, 56, 63, 64, 65, 119, 120, 200]) {
    const text = "salt.1893456000.".repeat(13).slice(0, length);
    assert.equal(sha256(text), right(text), `${length} letters`);
  }
});

test("the number is found, and nothing when there is none", () => {
  const asked = { salt: "a1b2.1893456000.", challenge: right("a1b2.1893456000.4711"), most: 5000, signature: "s" };
  assert.deepEqual(solve(asked), { salt: asked.salt, number: 4711, signature: "s" });
  assert.equal(solve({ ...asked, most: 100 }), null);
});
