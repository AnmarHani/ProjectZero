// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { byColumn, optionsOf, readAgain, withDates, withField, withNames } from "./options";
import type { TImportReview, TUnknownName } from "./service";

const review = {
  sheet: { kind: "csv", sheets: [], sheet: null, encoding: "utf-8", separator: "," },
  columns: [
    { index: 0, field: "title" },
    { index: 1, field: null },
    { index: 2, field: "due_date" },
  ],
} as unknown as TImportReview;

test("the options start from what the server matched", () => {
  assert.deepEqual(optionsOf(review).columns, { "0": "title", "2": "due_date" });
});

test("a field leaves the column that had it, with what was said about that column", () => {
  let options = withDates(optionsOf(review), 2, "dmy");
  options = withNames(options, 0, { Roof: "new" });
  const moved = withField(options, 1, "due_date");
  assert.deepEqual(moved.columns, { "0": "title", "1": "due_date" });
  assert.deepEqual(moved.dates, {});
  assert.deepEqual(moved.values, { "0": { Roof: "new" } });
  assert.deepEqual(withField(moved, 0, null).columns, { "1": "due_date" });
  assert.deepEqual(withField(moved, 0, null).values, {});
});

test("another encoding lets the server match the columns again", () => {
  const options = readAgain(withDates(optionsOf(review), 2, "dmy"), { encoding: "windows-1256" });
  assert.equal(options.columns, null);
  assert.equal(options.separator, ",");
  assert.deepEqual(options.dates, {});
});

test("answers add up for a column", () => {
  const options = withNames(withNames(optionsOf(review), 1, { Roof: "new" }), 1, { Garden: "" });
  assert.deepEqual(options.values, { "1": { Roof: "new", Garden: "" } });
});

test("names stand together by their column", () => {
  const names = [
    { column: 3, value: "a" },
    { column: 1, value: "b" },
    { column: 3, value: "c" },
  ] as TUnknownName[];
  assert.deepEqual(
    byColumn(names).map(({ column, names: found }) => [column, found.map(({ value }) => value)]),
    [
      [3, ["a", "c"]],
      [1, ["b"]],
    ]
  );
});
