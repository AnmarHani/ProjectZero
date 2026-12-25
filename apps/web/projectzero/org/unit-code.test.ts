// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { deriveUnitCode, editUnitCode, sanitizeUnitCode, syncUnitCode } from "./unit-code";

test("multi-word names derive uppercase initials up to 6 characters", () => {
  assert.equal(deriveUnitCode("Information Technology"), "IT");
  assert.equal(deriveUnitCode("Human Resources"), "HR");
  assert.equal(deriveUnitCode("Quality Assurance"), "QA");
  assert.equal(deriveUnitCode("Research & Development"), "RD");
  assert.equal(deriveUnitCode("Tier 2 Support"), "T2S");
  assert.equal(deriveUnitCode("One Two Three Four Five Six Seven"), "OTTFFS");
});

test("single-word names derive stripped uppercase alphanumerics up to 6 characters", () => {
  assert.equal(deriveUnitCode("Finance"), "FINANC");
  assert.equal(deriveUnitCode("Sales"), "SALES");
  assert.equal(deriveUnitCode("Ops"), "OPS");
  assert.equal(deriveUnitCode("IT"), "IT");
  assert.equal(deriveUnitCode("Engineering"), "ENGINE");
});

test("Arabic-only or punctuation-only names leave the code empty", () => {
  assert.equal(deriveUnitCode("تقنية المعلومات"), "");
  assert.equal(deriveUnitCode(""), "");
  assert.equal(deriveUnitCode("   ---   "), "");
});

test("manual edit sanitizes and stops auto-syncing from the English name", () => {
  let state = { code: "", autoSync: true };
  state = syncUnitCode(state, "Information Technology");
  assert.deepEqual(state, { code: "IT", autoSync: true });

  state = editUnitCode("inf-0199");
  assert.deepEqual(state, { code: "INF019", autoSync: false });

  state = syncUnitCode(state, "Human Resources");
  assert.deepEqual(state, { code: "INF019", autoSync: false });

  // Clearing the code manually keeps auto-sync off
  state = editUnitCode("");
  assert.deepEqual(state, { code: "", autoSync: false });
  state = syncUnitCode(state, "Finance");
  assert.deepEqual(state, { code: "", autoSync: false });
});

test("sanitizeUnitCode strips invalid characters and slices to 6", () => {
  assert.equal(sanitizeUnitCode("hr-2026!"), "HR2026");
  assert.equal(sanitizeUnitCode("قسم it"), "IT");
});
