// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { formatCode, isWholeCode, withDots } from "./code";

test("a code is shown as the server prints it, however it is typed", () => {
  assert.equal(formatCode(" abcd efgh-jklm xx"), "ABCD-EFGH-JKLM");
  assert.equal(formatCode("abcd"), "ABCD");
  assert.equal(formatCode("abcd-e"), "ABCD-E");
  assert.equal(formatCode("0o1i!ab2"), "AB2");
});

test("a whole code has twelve letters and digits", () => {
  assert.equal(isWholeCode("ABCD-EFGH-JKLM"), true);
  assert.equal(isWholeCode("ABCD-EFGH-JKL"), false);
});

test("what is still to be typed is shown as dots", () => {
  assert.equal(withDots("ABCD-E"), "ABCD-E•••-••••");
});
