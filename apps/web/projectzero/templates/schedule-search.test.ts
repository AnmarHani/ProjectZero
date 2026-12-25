// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { matchesSchedule } from "./schedule-search";

test("repeating work keeps title search in both languages, without matching hidden titles", () => {
  assert(matchesSchedule("Weekly review", " WEEKLY "));
  assert(matchesSchedule("خُطّة التسليم", "خطة"));
  assert(!matchesSchedule("Weekly review", "monthly"));
  assert(!matchesSchedule(null, "private"));
  assert(matchesSchedule(null, " "));
});
