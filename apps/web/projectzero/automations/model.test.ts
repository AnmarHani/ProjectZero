// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { ORGANIZATION, placeOf, scopeKey, visibleRows, type Place, type Row } from "./model";

const row = (id: string, place: Place, more: Partial<Row> = {}): Row => ({
  id,
  name: `Name ${id}`,
  description: "",
  place,
  state: "on",
  stopped_because: null,
  author: { id: "u1", display_name: "Sara" },
  last_run: null,
  can_edit: true,
  flow: true,
  steps: [],
  problems: 0,
  ...more,
});
const places = [
  { id: "p1", name: "Website" },
  { id: "department:p1", name: "IT" },
  { id: ORGANIZATION, name: "Whole organization" },
];
const rows = [
  row("a", { project: "p1" }, { last_run: { at: "", outcome: "failed" } }),
  row("b", { department: "p1" }, { state: "paused", description: "For new laptops" }),
  row("c", { organization: true }, { state: "off" }),
  row("d", { project: "gone" }),
];
const none = { search: "", place: "", state: "", result: "" };
const found = (filter: Partial<typeof none>) =>
  visibleRows(rows, places, { ...none, ...filter })
    .map(({ id }) => id)
    .join("");

test("a place becomes one text and comes back", () => {
  for (const place of [{ project: "x" }, { department: "x" }, { organization: true as const }])
    assert.deepEqual(placeOf(scopeKey(place)), place);
});

test("filters leave what fits, and never a place that the reader does not manage", () => {
  assert.equal(found({}), "abc");
  assert.equal(found({ place: "department:p1" }), "b");
  assert.equal(found({ state: "off" }), "bc");
  assert.equal(found({ result: "failed" }), "a");
  assert.equal(found({ result: "none" }), "bc");
  assert.equal(found({ search: "LAPTOP" }), "b");
  assert.equal(found({ search: "website" }), "a");
});
