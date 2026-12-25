// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TFormDraft } from "../types";
import {
  addQuestion,
  changeQuestion,
  fromRows,
  questionsBefore,
  questionsOf,
  removeQuestion,
  removeSection,
  rowsOf,
  step,
  withIds,
} from "./form-edit";

const texts = { en: "", ar: "" };

/** `make("A: a b | B: c")`: section A with the questions a and b, then section B with c. */
const make = (drawing: string): TFormDraft => ({
  sections: drawing.split(" | ").map((part) => {
    const [key, questions = ""] = part.split(":");
    return {
      key,
      title: texts,
      questions: questions
        .split(" ")
        .filter(Boolean)
        .map((name) => ({
          key: name,
          field_id: null,
          type: "text" as const,
          label: texts,
          help: texts,
          required: false,
          options: [],
        })),
    };
  }),
});

const draw = (form: TFormDraft | null) =>
  form?.sections.map(({ key, questions }) => [`${key}:`, ...questions.map((one) => one.key)].join(" ")).join(" | ");

const FORM = make("A: a b | B: c");

const drag = (key: string, to: number) => {
  const rows = rowsOf(FORM);
  const at = rows.findIndex((row) => row.key === key);
  const [moved] = rows.splice(at, 1);
  rows.splice(to, 0, moved);
  return draw(fromRows(rows, moved));
};

test("a dragged question goes where it was dropped, also into another section", () => {
  assert.equal(drag("a", 2), "A: b a | B: c");
  assert.equal(drag("a", 4), "A: b | B: c a");
  assert.equal(drag("c", 0), "A: c a b | B:", "above everything is the first section");
});

test("a dragged section takes its questions along", () => {
  assert.equal(drag("B", 0), "B: c | A: a b");
  assert.equal(drag("B", 1), "A: a b | B: c", "dropped among the questions of another, it stays behind it");
});

test("a question moves one place at a time, across the end of a section", () => {
  assert.equal(draw(step(FORM, "b", -1)), "A: b a | B: c");
  assert.equal(draw(step(FORM, "b", 1)), "A: a | B: b c");
  assert.equal(draw(step(FORM, "c", -1)), "A: a b c | B:");
  assert.equal(step(FORM, "a", -1), null);
  assert.equal(step(FORM, "c", 1), null);
});

test("a section changes places with the next one", () => {
  assert.equal(draw(step(FORM, "A", 1)), "B: c | A: a b");
  assert.equal(step(FORM, "A", -1), null);
  assert.equal(step(FORM, "B", 1), null);
});

test("a new question goes below the selected one, or to the end", () => {
  const added = (selected: string | null) => {
    const { form, key } = addQuestion(FORM, "text", selected);
    return draw(form)?.replace(key, "NEW");
  };
  assert.equal(added("a"), "A: a NEW b | B: c");
  assert.equal(added("A"), "A: a b NEW | B: c");
  assert.equal(added(null), "A: a b | B: c NEW");
});

test("the first question makes the first section", () => {
  const { form } = addQuestion({ sections: [] }, "dropdown", null);
  assert.equal(form.sections.length, 1);
  assert.equal(questionsOf(form)[0].options.length, 2);
});

test("removing a section keeps its questions", () => {
  assert.equal(draw(removeSection(FORM, "B")), "A: a b c");
  assert.equal(draw(removeSection(FORM, "A")), "B: a b c");
  assert.equal(draw(removeSection(make("A: a"), "A")), "A: a");
  assert.equal(draw(removeQuestion(FORM, "b")), "A: a | B: c");
});

test("IDs arrive without undoing what was typed meanwhile", () => {
  const option = { key: "o", id: null, label: texts };
  const sent = changeQuestion(FORM, "a", { options: [option] });
  const saved = changeQuestion(sent, "a", { field_id: "f1", options: [{ ...option, id: "o1" }] });
  const typed = changeQuestion(sent, "a", {
    label: { en: "Device", ar: "" },
    options: [{ ...option, key: "new" }, option],
  });
  const [question] = questionsOf(withIds(typed, saved));
  assert.equal(question.field_id, "f1");
  assert.equal(question.label.en, "Device");
  assert.deepEqual(
    question.options.map(({ key, id }) => [key, id]),
    [
      ["new", null],
      ["o", "o1"],
    ]
  );
});

test("a condition can ask about what stands above", () => {
  const form = make("A: a b | B: c d");
  const before = (key: string) => questionsBefore(form, key).map((question) => question.key);
  assert.deepEqual(before("a"), []);
  assert.deepEqual(before("b"), ["a"]);
  assert.deepEqual(before("B"), ["a", "b"]);
  assert.deepEqual(before("d"), ["a", "b", "c"]);
  assert.deepEqual(before("gone"), []);
});
