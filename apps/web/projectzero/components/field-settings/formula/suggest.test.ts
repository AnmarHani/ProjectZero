// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { insert, suggest, wordAt } from "./suggest";

test("inside a reference replace the whole name, leaving the expression after it intact", () => {
  const text = "ROUND({التكلفة}, 2)";
  const word = wordAt(text, 10)!;
  assert.deepEqual(word, { kind: "field", start: 6, end: 15, prefix: "الت" });
  assert.deepEqual(suggest(word, ["التكلفة", "السعر"], []), ["التكلفة"]);
  assert.equal(insert(text, word, "Cost }").text, "ROUND({Cost }}}, 2)");
  assert.equal(wordAt("1 + {", 5)?.prefix, "");
});

test("functions after operators and inside brackets respect existing parentheses", () => {
  const word = wordAt("1 + ro", 6)!;
  assert.deepEqual(suggest(word, [], ["IF", "ROUND"]), ["ROUND"]);
  assert.deepEqual(insert("1 + ro", word, "ROUND"), { text: "1 + ROUND()", caret: 10 });
  const text = "IF(TRUE, ROUN(1), 2)";
  assert.equal(insert(text, wordAt(text, 11)!, "ROUND").text, "IF(TRUE, ROUND(1), 2)");
  assert.equal(wordAt("1 + ", 4), undefined);
});

test("no suggestions inside text, after a field or after an opening parenthesis", () => {
  for (const text of ['"IF', "“{اسم", '"a""{field', "{اسم}", "IF("]) assert.equal(wordAt(text, text.length), undefined);
});

test("opening a reference before existing arguments does not swallow them", () => {
  for (const rest of [", 2)", ", {Digits})", ")"]) {
    const text = "ROUND({P" + rest;
    assert.equal(insert(text, wordAt(text, 8)!, "Price").text, "ROUND({Price}" + rest);
  }
});
