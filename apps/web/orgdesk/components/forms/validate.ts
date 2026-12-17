// SPDX-License-Identifier: AGPL-3.0-only

import type { TAnswerErrors, TAnswers, TForm, TFormQuestion } from "./types";

// As the server reads it: up to 14 digits before the point and 6 after it.
const NUMBER = /^[+-]?(\d{1,14}(\.\d{0,6})?|\.\d{1,6})$/;

const problemOf = ({ type, required }: TFormQuestion, answer: TAnswers[string] | undefined): string | null => {
  const given = typeof answer === "string" ? answer.trim() : answer;
  // A box that has to be ticked is not answered by leaving it empty.
  if (!given) return required ? "required" : null;
  if (type === "number" && !NUMBER.test(String(given))) return "not_a_number";
  return null;
};

/** Says quickly what the server would refuse. The server checks everything again. */
export const validateAnswers = (form: TForm, answers: TAnswers): TAnswerErrors =>
  Object.fromEntries(
    form.sections
      .flatMap(({ questions }) => questions)
      .flatMap((question) => {
        const problem = problemOf(question, answers[question.field_id]);
        return problem ? [[question.field_id, problem]] : [];
      })
  );

/** The question to go to after a failed send: the first one on the page with an error. */
export const firstInvalid = (form: TForm, errors: TAnswerErrors): string | undefined =>
  form.sections.flatMap(({ questions }) => questions).find(({ field_id }) => errors[field_id])?.field_id;
