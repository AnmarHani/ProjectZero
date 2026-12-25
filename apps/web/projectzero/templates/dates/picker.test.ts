/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { fromRule, toRule, dayCount, startRule, units } from "./picker";

test("all controls round-trip including working days, sub-items, holidays and cycles", () => {
  for (const unit of units)
    for (const n of [1, 5])
      for (const dayOff of ["next", "previous", "keep"] as const)
        for (const anchor of ["START", "TODAY", "{{first_day}}", "{{#3.start}}", "{{#3.due}}", "{{cycle1.end}}"]) {
          const value = { ...startRule, unit, n, dayOff, anchor, direction: "before" as const };
          assert.deepEqual(fromRule(toRule(value)), value);
        }
  assert.deepEqual(fromRule("START"), startRule);
  assert.equal(fromRule("TODAY - 10")?.n, 10);
  assert.equal(dayCount("٠١"), 1);
  assert.equal(dayCount("۵"), 5);
  assert.equal(dayCount("-5"), null);
});

test("preserve typed rules outside the wizard without rewriting them", () => {
  for (const value of [
    "",
    "2027-01-06",
    "START + 1 days",
    "START - 1 week + 1 day",
    "START + 1wd",
    "MONTHEND(START)",
    'ONWORKDAY(TODAY, "last")',
    "{{#1.end}}",
    "{{cycle1.due}}",
    "{{x + 1 day}}",
  ])
    assert.equal(fromRule(value), null);
});
