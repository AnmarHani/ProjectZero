/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { join, menuPosition, split } from "./tokens";

test("variable names, expressions and Arabic text round trip without evaluating rules", () => {
  for (const text of [
    "Onboard {{employee}}",
    "{{first}}{{second}}",
    "Due {{first_day + 1 week}}",
    "{{",
    "أهلاً {{ employee }} بك",
    "<tag>{{}}",
  ])
    assert.equal(join(split(text)), text);
  assert.deepEqual(split("{{first}}{{second}}"), [
    { expr: "{{first}}", key: "first" },
    { expr: "{{second}}", key: "second" },
  ]);
  assert.deepEqual(split("{{first_day + 1 week}}"), [{ expr: "{{first_day + 1 week}}" }]);
  assert.equal(menuPosition("Hi {{there", 5), 2);
  assert.equal(menuPosition("https://", 8, true), 0);
  assert.equal(menuPosition("نص /", 4, true), 1);
});
