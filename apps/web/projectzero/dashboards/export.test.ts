// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { csvFileName, filenameFromDisposition } from "./export";

const DAY = new Date(2026, 11, 18, 12, 0);

test("csvFileName names the file after the widget and the day", () => {
  assert.equal(csvFileName("Work items by state", DAY), "Work items by state 2026-12-18.csv");
  assert.equal(csvFileName("الطلبات حسب القسم", DAY), "الطلبات حسب القسم 2026-12-18.csv");
  assert.equal(csvFileName("Q4: Sales / IT", DAY), "Q4 Sales IT 2026-12-18.csv");
});

test("filenameFromDisposition reads plain and UTF-8 headers", () => {
  assert.equal(filenameFromDisposition('attachment; filename="report.csv"'), "report.csv");
  assert.equal(
    filenameFromDisposition(
      "attachment; filename=\"fallback.csv\"; filename*=UTF-8''%D8%A7%D9%84%D8%B7%D9%84%D8%A8%D8%A7%D8%AA.csv"
    ),
    "الطلبات.csv"
  );
  assert.equal(filenameFromDisposition("attachment; filename=items.csv"), "items.csv");
  assert.equal(filenameFromDisposition(undefined), undefined);
});
