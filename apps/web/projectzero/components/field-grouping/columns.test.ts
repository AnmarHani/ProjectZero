/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { fieldGroupColumns } from "./columns";

const nameOf = (id: string) => (id === "a" ? "Sara" : "Amal");
const field = { options: [], config: {} };

test("active options in field order, held archived options last and a fallback for missing translations", () => {
  const options = ["Old", "Blue", "Amber", "Unused"].map((id, index) => ({
    id,
    color: "#444444",
    archived: index === 0 || index === 3,
    label: { en: id, ar: "", label: id },
  }));
  for (const type of ["dropdown", "labels"] as const) {
    const columns = fieldGroupColumns({ ...field, type, options }, ["Amber", "Old"], "ar", "بلا", nameOf);
    assert.deepEqual(
      columns.map(({ name }) => name),
      ["Blue", "Amber", "Old", "بلا"]
    );
    assert.equal(columns[0].color, "#444444");
    assert.equal(columns.at(-1)?.id, "None");
  }
});
test("checkbox groups use the server's two states, including unchecked for missing values", () => {
  assert.deepEqual(fieldGroupColumns({ ...field, type: "checkbox" }, [], "en", "None", nameOf), [
    { id: "True", name: "Yes" },
    { id: "False", name: "No" },
  ]);
});
test("people by name, ratings by value and dates in chronological order with empty values last", () => {
  const columns = (type: "person" | "rating" | "date", ids: string[]) =>
    fieldGroupColumns({ ...field, type }, ids, "en", "None", nameOf);
  assert.deepEqual(
    columns("person", ["a", "b"]).map((c) => c.name),
    ["Amal", "Sara", "None"]
  );
  assert.deepEqual(
    columns("date", ["2026-12-04", "2026-12-03"]).map((c) => c.id),
    ["2026-12-03", "2026-12-04", "None"]
  );
  assert.deepEqual(
    columns("rating", ["5", "1", "None"]).map((c) => c.name),
    ["1 of 5", "5 of 5", "None"]
  );
});

test("a formula that gives a checkbox groups like a checkbox", () => {
  assert.deepEqual(
    fieldGroupColumns({ ...field, type: "formula", config: { result_type: "checkbox" } }, [], "en", "None", nameOf),
    [
      { id: "True", name: "Yes" },
      { id: "False", name: "No" },
    ]
  );
});
