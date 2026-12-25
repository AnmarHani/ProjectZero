// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { groupTeams } from "./group-teams";

test("team sections start with shared teams and keep departments with similar names apart", () => {
  const unit = { name: { en: "Office", ar: "المكتب", label: "Office" }, member_count: 1 };
  const first = { id: "first", ...unit, code: "A" };
  const second = { id: "second", ...unit, code: "B" };
  const rows = [
    { id: "a", ...unit, department: first },
    { id: "b", ...unit, department: second },
    { id: "c", ...unit, department: null },
    { id: "d", ...unit, department: first },
  ];
  assert.deepEqual(
    groupTeams(rows, "en").map(({ teams }) => teams.map(({ id }) => id)),
    [["c"], ["a", "d"], ["b"]]
  );
  assert.deepEqual(groupTeams([], "ar"), []);
});
