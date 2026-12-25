// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { parse } from "./clipboard";
test("Windows rows, tabs and trailing cells survive paste without an extra row", () => {
  assert.deepEqual(parse("A\tB\r\nC\t\r\n"), [
    ["A", "B"],
    ["C", ""],
  ]);
  assert.deepEqual(parse("A\n\nB\n"), [["A"], [""], ["B"]]);
  assert.deepEqual(parse(""), []);
});
test("quoted fields take embedded tabs, doubled quotes and line breaks", () => {
  assert.deepEqual(parse('"a\t""b""\r\nc"\tد'), [['a\t"b"\nc', "د"]]);
});
