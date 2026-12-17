// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TForm, TFormQuestion } from "./types";
import { firstInvalid, validateAnswers } from "./validate";

const TYPES: TFormQuestion["type"][] = ["text", "long_text", "number", "date", "dropdown", "checkbox"];

const form = (required: boolean): TForm => {
  const texts = { en: "", ar: "" };
  const questions = TYPES.map((type) => ({ field_id: type, type, label: texts, help: texts, required, options: [] }));
  return {
    sections: [
      { key: "a", title: texts, questions: questions.slice(0, 3) },
      { key: "b", title: texts, questions: questions.slice(3) },
    ],
  };
};

const FILLED = {
  text: "New laptop",
  long_text: "Mine is broken",
  number: "1850.50",
  date: "2027-01-31",
  dropdown: "id",
  checkbox: true,
};

test("a full form has no errors", () => {
  assert.deepEqual(validateAnswers(form(true), FILLED), {});
});

test("an empty form names every required question and no other", () => {
  const required = Object.fromEntries(TYPES.map((type) => [type, "required"]));
  assert.deepEqual(validateAnswers(form(true), {}), required);
  assert.deepEqual(validateAnswers(form(true), { text: "  ", number: "", date: null, checkbox: false }), required);
  assert.deepEqual(validateAnswers(form(false), {}), {});
});

test("a number is digits with one point", () => {
  const problem = (number: string) => validateAnswers(form(false), { number }).number;
  for (const good of ["0", "-3", "1850.", ".5", "12345678901234.123456"]) assert.equal(problem(good), undefined, good);
  for (const bad of ["1,850", "12a", "1.2.3", ".", "-", "123456789012345", "0.1234567"])
    assert.equal(problem(bad), "not_a_number", bad);
});

test("the first error on the page comes first, whatever the order of the errors", () => {
  assert.equal(firstInvalid(form(true), { date: "required", number: "not_a_number" }), "number");
  assert.equal(firstInvalid(form(true), {}), undefined);
});
