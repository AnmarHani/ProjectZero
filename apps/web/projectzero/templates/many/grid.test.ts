// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import {
  blank,
  cellsOf,
  displayCell,
  fillDown,
  nonempty,
  paste,
  projectDetails,
  remap,
  removeRows,
  rowOf,
  setCell,
} from "./grid";
import type { Column } from "./grid";
const rows = [
  ["a", "1"],
  ["b", "2"],
  ["c", "3"],
];
test("pasting five rows from the second row grows the table and crops extra columns", () => {
  assert.deepEqual(paste(rows, { row: 1, column: 1 }, [["one", "skip"], ["two"], ["three"], ["four"], ["five"]]).rows, [
    rows[0],
    ["b", "one"],
    ["c", "two"],
    ["", "three"],
    ["", "four"],
    ["", "five"],
  ]);
  const refused = paste(rows, { row: 1, column: 0 }, Array(100).fill(["x"]));
  assert.equal(refused.rows, rows);
  assert.equal(refused.refused, 101);
});
test("fill to selection or end, edit and remove without changing earlier rows", () => {
  const at = { row: 0, column: 0 };
  assert.deepEqual(fillDown(rows, at, 1), [rows[0], ["a", "2"], rows[2]]);
  assert.deepEqual(fillDown(rows, at), [rows[0], ["a", "2"], ["a", "3"]]);
  assert.deepEqual(removeRows(setCell(rows, at, "z"), [1]), [["z", "1"], rows[2]]);
  assert.deepEqual(rows[0], ["a", "1"]);
});
test("ordered columns preserve exact money and false and distinguish the start day from a variable", () => {
  const columns: Column[] = [
    { key: "start", type: "date", label: "Start" },
    { key: "var:start", type: "money", label: "Cost" },
    { key: "var:ready", type: "yes_no", label: "Ready" },
  ];
  const cells = cellsOf(columns, { start: "2027-01-02", values: { start: "100.20", ready: false } });
  assert.deepEqual(cells, ["2027-01-02", "100.20", "false"]);
  assert.deepEqual(rowOf(columns, cells), { start: "2027-01-02", values: { start: "100.20", ready: "false" } });
  assert.deepEqual(rowOf(columns, blank(3)), { values: {} });
  assert.deepEqual(remap([cells], columns, [columns[2], columns[0]]), [["false", "2027-01-02"]]);
});

test("only dates and quantities show Western digits and selected people keep their stored ID", () => {
  const day = { key: "start", label: "Start", type: "date" } as const;
  assert.equal(displayCell(day, "١٩ يناير ۲۰۲۷"), "19 يناير 2027");
  assert.equal(displayCell({ ...day, type: "text" }, "الجزء ١٩"), "الجزء ١٩");
  const person: Column = { key: "var:who", label: "Who", type: "person", labels: new Map([["id", "Sam"]]) };
  assert.equal(displayCell(person, "id"), "Sam");
  assert.deepEqual(rowOf([person], ["id"]), { values: { who: "id" } });
});

test("project details follow their row and pasted cells cannot set a single-use upload", () => {
  const columns: Column[] = [
    { key: "project.name", type: "text", label: "Name" },
    { key: "project.identifier", type: "text", label: "Code" },
    { key: "project.lead", type: "person", label: "Lead" },
    projectDetails,
  ];
  const seed = cellsOf(columns, {
    values: {},
    project: { name: "Orchard", identifier: "ORC", description: "", lead: null, cover_image_asset: "single-use" },
  });
  const next = paste(
    [seed],
    { row: 0, column: 0 },
    [
      ["Apple", "APP", "", "forged"],
      ["Pear", "PEAR", "Adam"],
    ],
    20,
    3
  ).rows;
  assert.deepEqual(rowOf(columns, next[0]), {
    values: {},
    project: { name: "Apple", identifier: "APP", description: "", lead: null },
  });
  assert.deepEqual(rowOf(columns, setCell(next, { row: 0, column: 2 }, "Lina")[0]).project?.lead, "Lina");
  const [remaining] = removeRows(next, [0]);
  assert.deepEqual(rowOf(columns, remaining), {
    values: {},
    project: { name: "Pear", identifier: "PEAR", lead: "Adam" },
  });
  assert.equal(nonempty(cellsOf(columns, { values: {}, project: { description: "draft" } }), 3), false);
});
