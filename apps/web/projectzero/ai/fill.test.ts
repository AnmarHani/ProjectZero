// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { emptySide, LONGEST_TEXT, linesOf, markOf, splitLines, stillProposed, targetOf } from "./fill";
import type { TFillPair } from "./fill";

const FORM: TFillPair[] = [
  { key: "name", about: "department", en: "Human resources", ar: "" },
  { key: "code", about: "description", en: "", ar: "" },
  { key: "help", about: "help", en: "  ", ar: " لمن يطلب جهازًا " },
  { key: "both", about: "option", en: "Laptop", ar: "حاسوب محمول", max: 80 },
];

test("the side with text is the source and the empty side is filled; a pair with both or neither is left out", () => {
  assert.deepEqual(FORM.map(emptySide), ["ar", null, "en", null]);
  assert.deepEqual(linesOf(FORM), [
    { n: 1, text: "Human resources", about: "department", to: "ar", max: 255 },
    { n: 3, text: "لمن يطلب جهازًا", about: "help", to: "en", max: 255 },
  ]);
});

test("a text too long for the server, or past the last line it takes, is counted as not translated", () => {
  const long = { n: 1, text: "x".repeat(LONGEST_TEXT + 1), about: "description" as const, to: "ar" as const, max: 9 };
  const short = { ...long, n: 2, text: "Short" };
  assert.deepEqual(splitLines([long, short]), [[short], [long]]);
  const many = Array.from({ length: 401 }, (_, index) => ({ ...short, n: index + 1 }));
  const [sent, cannot] = splitLines(many);
  assert.equal(sent.length, 400);
  assert.deepEqual(cannot, [many[400]]);
});

test("a field that the person typed in while the answer came keeps what they typed", () => {
  const [line] = linesOf(FORM);
  assert.equal(targetOf(FORM, "name", line), FORM[0]);
  const typed = [{ ...FORM[0], ar: "الموارد" }, ...FORM.slice(1)];
  assert.equal(targetOf(typed, "name", line), null);
});

test("a line finds its row by key after rows moved, and nothing when the row is gone or its source changed", () => {
  const [, line] = linesOf(FORM);
  const moved = [FORM[2], FORM[0]];
  assert.equal(targetOf(moved, "help", line), FORM[2]);
  assert.equal(targetOf([FORM[0]], "help", line), null);
  assert.equal(targetOf([{ ...FORM[2], ar: "لشخص آخر" }], "help", line), null);
});

test("a filled text keeps its mark until it is changed", () => {
  const proposed = {
    [markOf("name", "ar")]: "الموارد البشرية",
    [markOf("help", "en")]: "For whoever asks for a device",
  };
  const now = [{ ...FORM[0], ar: "الموارد البشرية" }, FORM[1], { ...FORM[2], en: "For someone else" }];
  assert.deepEqual(stillProposed(now, proposed), { [markOf("name", "ar")]: "الموارد البشرية" });
});

test("a choice uses only the relevant source question and is discarded if its context changes", () => {
  const form: TFillPair[] = [
    { key: "a", about: "option", en: "Large", ar: "", context: { en: "Shirt size", ar: "المقاس" } },
  ];
  const [asked] = linesOf(form);
  assert.equal(asked.context, "Shirt size");
  assert.equal(targetOf(form, "a", asked), form[0]);
  assert.equal(targetOf([{ ...form[0], context: { en: "Monitor size" } }], "a", asked), null);
  assert.equal(linesOf([{ ...form[0], context: { en: "ش".repeat(290) } }])[0].context?.length, 255);
});
