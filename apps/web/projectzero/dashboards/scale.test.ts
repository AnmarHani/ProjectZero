// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { axisOf, everyNth, paths } from "./scale";

test("an axis has round lines and holds every value", () => {
  assert.deepEqual(axisOf([3, 7, null], true).lines, [0, 5, 10]);
  assert.deepEqual(axisOf([1], true).lines, [0, 1]);
  assert.deepEqual(axisOf([0.2, 0.9], false).lines, [0, 0.5, 1]);
  assert.deepEqual(axisOf([], true).lines, [0, 1]);
  const { lines, at } = axisOf([-4, 12], true);
  assert.ok(lines[0] <= -4 && lines[lines.length - 1] >= 12 && lines.includes(0));
  assert.equal(at(lines[0]), 0);
  assert.equal(at(lines[lines.length - 1]), 1);
});

test("a name is left out rather than cut", () => {
  assert.equal(everyNth(["Dec 7", "Dec 14"], 400), 1);
  assert.equal(
    everyNth(
      Array.from({ length: 30 }, () => "Dec 14"),
      400
    ),
    4
  );
  assert.equal(everyNth([], 400), 1);
});

test("a missing value breaks the line", () => {
  assert.equal(paths([0, 1, null, 0.5]).length, 2);
  assert.deepEqual(paths([null, null]), []);
});
