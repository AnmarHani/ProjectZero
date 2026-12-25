// SPDX-License-Identifier: AGPL-3.0-only

import { decimalsOf, isEmptyValue } from "@/projectzero/fields/format";
import type { TFieldValue } from "@/projectzero/fields/types";
import type { TAnswerErrors, TAnswers, TForm, TFormQuestion } from "./types";

// As the server reads them. It takes `.5` and `+5` as a number and not as an amount.
const NUMBER = /^[+-]?(\d{1,14}(\.\d{0,6})?|\.\d{1,6})$/;
const MONEY = /^-?\d{1,14}(\.\d+)?$/;
const DATE_AND_TIME = /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)$/;
const LINK = /^https?:\/\/[^\s/]\S*$/i;
const EMAIL = /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/;
const PHONE = /^[+(]{0,2}\d[\d ().\-/]*((ext\.?|x|#) ?\d{1,6})?$/i;

const isWhole = (value: TFieldValue, from: number, to: number) =>
  /^\d+$/.test(String(value)) && Number(value) >= from && Number(value) <= to;

const isPhone = (value: string) => {
  // Arabic keyboards write ٠١٢٣٤٥٦٧٨٩.
  const western = value.replace(/[٠-٩]/g, (digit) => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));
  const digits = western.replace(/\D/g, "").length;
  return digits >= 3 && digits <= 20 && PHONE.test(western);
};

/** What is wrong with one answer, as a code. */
export const problemOf = (
  { type, required, config }: Pick<TFormQuestion, "type" | "required" | "config">,
  answer: TFieldValue | undefined
): string | null => {
  const given = typeof answer === "string" ? answer.trim() : answer;
  // A box that has to be ticked is not answered by leaving it empty.
  if (isEmptyValue(given) || given === false) return required ? "required" : null;
  switch (type) {
    case "number":
      return NUMBER.test(String(given)) ? null : "not_a_number";
    case "money":
      if (!MONEY.test(String(given))) return "not_money";
      return (String(given).split(".")[1]?.length ?? 0) > decimalsOf(config?.currency) ? "too_many_decimals" : null;
    case "datetime":
      return DATE_AND_TIME.test(String(given)) && !Number.isNaN(Date.parse(String(given))) ? null : "not_a_datetime";
    case "email":
      return EMAIL.test(String(given)) ? null : "not_an_email";
    case "phone":
      return isPhone(String(given)) ? null : "not_a_phone";
    case "labels":
    case "people":
    case "files":
      return Array.isArray(given) && given.length > 20 ? "too_many_values" : null;
    case "rating":
      return isWhole(given, 1, 5) ? null : "not_a_rating";
    case "progress":
      return isWhole(given, 0, 100) ? null : "not_a_percentage";
    case "link":
      if (String(given).length > 2000) return "too_long";
      return LINK.test(String(given)) ? null : "not_a_link";
    default:
      return null;
  }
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
