// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_PAGE, fileName, knownPage } from "./page";

const DAY = new Date(2026, 11, 8, 23, 30);

test("the file is named after the dashboard and the day", () => {
  assert.equal(fileName("Requests overview", DAY), "Requests overview 2026-12-08.pdf");
  assert.equal(fileName("طلبات القسم", DAY), "طلبات القسم 2026-12-08.pdf");
});

test("a name keeps no character that a file system refuses", () => {
  assert.equal(fileName('Q4: "Sales" / Support', DAY), "Q4 Sales Support 2026-12-08.pdf");
  assert.equal(fileName(" \u0007 ", DAY), "2026-12-08.pdf");
});

test("the remembered page is used only when it is known", () => {
  assert.deepEqual(knownPage({ size: "LETTER", orientation: "portrait" }), { size: "LETTER", orientation: "portrait" });
  assert.deepEqual(knownPage({ size: "A3" as never }), DEFAULT_PAGE);
  assert.deepEqual(knownPage(null), DEFAULT_PAGE);
});
