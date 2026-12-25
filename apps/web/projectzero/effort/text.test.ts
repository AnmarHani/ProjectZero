// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { effortParts, parseEffort } from "./text";

const DAY = 450;

test("an estimate is read in both languages, and a day is the organization's", () => {
  for (const [typed, minutes] of [
    ["4h", 240],
    ["1d 2h", 570],
    ["1.5", 90],
    ["1,5 h", 90],
    ["90 min", 90],
    ["٤ ساعات", 240],
    ["1 يوم و 2 س", 570],
    ["", 0],
    ["0", 0],
  ] as const)
    assert.equal(parseEffort(typed, DAY), minutes, typed);
});

test("what is no estimate is not guessed", () => {
  for (const typed of ["soon", "4x", "1 2", "h", "-4h", "4h later", "10001h"])
    assert.equal(parseEffort(typed, DAY), null, typed);
});

test("what was read is written in the same way again", () => {
  assert.deepEqual(effortParts(570, DAY), [
    ["d", 1],
    ["h", 2],
  ]);
  assert.deepEqual(effortParts(45, DAY), [["m", 45]]);
});
