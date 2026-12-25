// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TFieldType, TFieldValue } from "@/projectzero/fields/types";
import type { TForm, TFormQuestion } from "./types";
import { firstInvalid, problemOf, validateAnswers } from "./validate";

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

/** The code for each answer to a field of this type. */
const codes = (type: TFieldType, answers: TFieldValue[], { required = false, currency = "USD" } = {}) =>
  answers.map((answer) => problemOf({ type, required, config: { currency } }, answer));

const many = (length: number) => Array.from({ length }, (_, at) => String(at));
const LONG = `https://a.example/${"x".repeat(1982)}`;

test("an amount has no more decimals than its currency, and is not rounded", () => {
  assert.deepEqual(codes("money", ["1850.50", "-3", "0.5", "99999999999999"]), [null, null, null, null]);
  assert.deepEqual(codes("money", ["10.005"]), ["too_many_decimals"]);
  assert.deepEqual(codes("money", ["10.005", "10.0005"], { currency: "KWD" }), [null, "too_many_decimals"]);
  assert.deepEqual(codes("money", ["10", "10.5"], { currency: "JPY" }), [null, "too_many_decimals"]);
  assert.deepEqual(
    codes("money", ["1e3", "1,850", "ten", ".5", "5.", "+5", "123456789012345"]),
    Array(7).fill("not_money")
  );
});

test("a date with a time needs an offset", () => {
  assert.deepEqual(codes("datetime", ["2027-01-31T09:30:00+03:00", "2027-01-31T06:30:00Z"]), [null, null]);
  assert.deepEqual(
    codes("datetime", ["2027-01-31T09:30:00", "2027-01-31", "2027-13-01T00:00:00Z"]),
    Array(3).fill("not_a_datetime")
  );
});

test("the limits of the other types", () => {
  assert.deepEqual(codes("rating", [1, 5, 0, 6, 3.5]), [null, null, ...Array(3).fill("not_a_rating")]);
  assert.deepEqual(codes("progress", [0, 100, "80"]), [null, null, null]);
  assert.deepEqual(codes("progress", [101, -1, "half", 0.5]), Array(4).fill("not_a_percentage"));
  assert.deepEqual(codes("link", ["https://example.com/a?b=c", "HTTP://example.com", LONG]), [null, null, null]);
  assert.deepEqual(
    codes("link", ["javascript:alert(1)", "ftp://x", "example.com", "https://", "https:// x"]),
    Array(5).fill("not_a_link")
  );
  assert.deepEqual(codes("link", [`${LONG}x`]), ["too_long"]);
  assert.deepEqual(codes("labels", [["a"], many(20), many(21)]), [null, null, "too_many_values"]);
  assert.deepEqual(codes("people", [["a"], many(20), many(21)]), [null, null, "too_many_values"]);
  assert.deepEqual(codes("person", ["id"]), [null]);
  assert.deepEqual(codes("department", [{ id: "d", name: "Finance" }]), [null]);
  assert.deepEqual(codes("email", ["sara@example.com", " a.b+c@mail.example.org "]), [null, null]);
  assert.deepEqual(codes("email", ["sara", "sara@example", "a b@example.com"]), Array(3).fill("not_an_email"));
  assert.deepEqual(codes("phone", ["+962 6 500 0000", "(06) 500-0000 ext. 12", "٠٦٥٠٠"]), [null, null, null]);
  assert.deepEqual(codes("phone", ["12", "call me", "5".repeat(21)]), Array(3).fill("not_a_phone"));
  assert.deepEqual(codes("file", [{ id: "f", name: "a.pdf", size: 1 }]), [null]);
  assert.deepEqual(codes("relation", [{ private: true }], { required: true }), [null]);
});

test("an empty field is wrong only where it is required, and nothing done yet is an answer", () => {
  const types: TFieldType[] = [
    "money",
    "datetime",
    "labels",
    "person",
    "rating",
    "progress",
    "link",
    "file",
    "files",
    "people",
    "department",
    "email",
    "phone",
    "relation",
  ];
  for (const type of types) {
    assert.deepEqual(codes(type, [null, "", []]), [null, null, null], type);
    assert.deepEqual(codes(type, [null, "", []], { required: true }), Array(3).fill("required"), type);
  }
  assert.deepEqual(codes("progress", [0], { required: true }), [null]);
});
