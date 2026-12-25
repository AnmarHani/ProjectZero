// SPDX-License-Identifier: AGPL-3.0-only

// When a question, a section or an approval step applies. The server reads the same trees in `req/conditions.py`, and
// `apps/api/projectzero/tests/conditions.json` holds both to one meaning.

import { shiftIsoDate } from "@/projectzero/components/condition-builder/operators";
import {
  childrenOf,
  groupKeyOf,
  isEmptyTree,
  lookupOf,
  notChildOf,
  propertyKeyOf,
} from "@/projectzero/components/condition-builder/tree";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import type { TForm } from "@/projectzero/components/forms/types";
import { problemOf } from "@/projectzero/components/forms/validate";
import { isEmptyValue } from "@/projectzero/fields/format";
import { asSent } from "@/projectzero/fields/types";
import type { TFieldConfig, TFieldType, TFieldValue, TItemValues } from "@/projectzero/fields/types";

/** What stands for the requester in a condition, where a question has its key. */
export const DEPARTMENT_OPERAND = "@department";

/** For relative days, in the time zone of the organization. Its week starts on `week_starts`, where Monday is 0. */
export type TCalendar = { today: string; timezone: string; week_starts: number };

/** An answer as it is compared: a number in millionths, a day or a text, a ticked box, or what was chosen. */
export type TAnswered = bigint | string | true | ReadonlySet<string>;
/** By the key of the question. What is empty or was not asked is not in it. */
export type TAllAnswered = ReadonlyMap<string, TAnswered>;

export type TConditional = { only_when?: TConditionTree | null };
type TAskedQuestion = TConditional & {
  key?: string;
  field_id: string;
  type: TFieldType;
  options: { key?: string; id: string }[];
  config?: TFieldConfig;
};
type TAskedSection<Q> = TConditional & { questions: Q[] };

const NUMBERS = new Set<TFieldType>(["number", "money", "rating"]);
const NUMBER = /^([+-]?)(\d*)(?:\.(\d{0,6}))?$/;
const SPAN = /^(past|next):([1-9]\d{0,2}):([dwm])$/;

const millionths = (text: string): bigint | null => {
  const found = NUMBER.exec(/e/i.test(text) ? Number(text).toFixed(6) : text.trim());
  if (!found || !(found[2] || found[3])) return null;
  const size = BigInt(`${found[2] || 0}${(found[3] ?? "").padEnd(6, "0")}`);
  return found[1] === "-" ? -size : size;
};

/** The same day `count` months later or earlier, or the last day of that month when it is shorter. */
const monthsFrom = (day: string, count: number) => {
  const [year, month, date] = day.split("-").map(Number);
  const last = new Date(Date.UTC(year, month + count, 0)).getUTCDate();
  return new Date(Date.UTC(year, month - 1 + count, Math.min(date, last))).toISOString().slice(0, 10);
};

/** The first and the last day of a relative word. Null is an open end. */
export function daysOf(word: string, { today, week_starts }: TCalendar): [string | null, string | null] | null {
  const yesterday = shiftIsoDate(today, -1);
  const tomorrow = shiftIsoDate(today, 1);
  const [year, month] = today.split("-").map(Number);
  const since = (months: number) => {
    const first = `${year}-${String(month - ((month - 1) % months)).padStart(2, "0")}-01`;
    return [first, shiftIsoDate(monthsFrom(first, months), -1)] as [string, string];
  };
  switch (word) {
    case "today":
      return [today, today];
    case "yesterday":
      return [yesterday, yesterday];
    case "tomorrow":
      return [tomorrow, tomorrow];
    case "before_today":
      return [null, yesterday];
    case "after_today":
      return [tomorrow, null];
    case "this:w": {
      const first = shiftIsoDate(today, -((new Date(today).getUTCDay() + 6 - week_starts + 7) % 7));
      return [first, shiftIsoDate(first, 6)];
    }
    case "this:m":
      return since(1);
    case "this:q":
      return since(3);
    case "this:y":
      return since(12);
  }
  const span = SPAN.exec(word);
  if (!span) return null;
  const count = Number(span[2]) * (span[1] === "next" ? 1 : -1);
  const other = span[3] === "m" ? monthsFrom(today, count) : shiftIsoDate(today, count * (span[3] === "w" ? 7 : 1));
  return span[1] === "past" ? [other, today] : [today, other];
}

/** Whether a condition is met. What no answer is known to meets only "is empty" and "is not ticked". */
export function holds(tree: TConditionTree | null | undefined, answers: TAllAnswered, calendar: TCalendar): boolean {
  if (!tree || isEmptyTree(tree)) return true;
  const inner = notChildOf(tree);
  if (inner) return !holds(inner, answers, calendar);
  const group = groupKeyOf(tree);
  if (group === "and") return childrenOf(tree).every((child) => holds(child, answers, calendar));
  if (group === "or") return childrenOf(tree).some((child) => holds(child, answers, calendar));
  return Object.entries(tree).every(([name, raw]) =>
    isMet(lookupOf(name), raw as string | boolean, answers.get(propertyKeyOf(name)), calendar)
  );
}

function isMet(lookup: string, raw: string | boolean, value: TAnswered | undefined, calendar: TCalendar): boolean {
  if (lookup === "isnull") return (value === undefined) === raw;
  if (typeof raw === "boolean") return (value === true) === raw;
  if (value === undefined || value === true) return false;
  if (typeof value === "object") return raw.split(",").some((one) => value.has(one.trim()));
  if (lookup === "icontains") return String(value).toLowerCase().includes(raw.toLowerCase());

  const like = (text: string) => (typeof value === "bigint" ? millionths(text) : text.trim());
  const isWithin = (first: bigint | string | null, last: bigint | string | null) =>
    (first === null || first <= value) && (last === null || value <= last);
  if (lookup === "relative") {
    const days = daysOf(raw, calendar);
    return !!days && isWithin(...days);
  }
  const [first, last] = lookup === "range" ? raw.split(",").map(like) : [like(raw), null];
  if (first === null || first === undefined || last === undefined) return false;
  switch (lookup) {
    case "range":
      return last !== null && isWithin(first, last);
    case "gt":
      return value > first;
    case "gte":
      return value >= first;
    case "lt":
      return value < first;
    case "lte":
      return value <= first;
    default:
      return value === first;
  }
}

/** Nothing for an answer that does not fit its question: nobody can have meant it. */
function answered(question: TAskedQuestion, given: TFieldValue | undefined, { timezone }: TCalendar) {
  const value = asSent(typeof given === "string" ? given.trim() : (given ?? null));
  if (isEmptyValue(value) || value === false || problemOf({ ...question, required: false }, value)) return undefined;
  if (value === true) return true;
  const { type, options } = question;
  if (NUMBERS.has(type)) return millionths(String(value)) ?? undefined;
  if (type === "datetime") return new Date(String(value)).toLocaleDateString("sv-SE", { timeZone: timezone });
  if (Array.isArray(value) || ["dropdown", "person", "department", "file"].includes(type)) {
    const ids = [value].flat().map(String);
    const keys = new Map(options.map(({ id, key }) => [id, key ?? id]));
    const chosen = type === "dropdown" || type === "labels" ? ids.flatMap((id) => keys.get(id) ?? []) : ids;
    return chosen.length > 0 ? new Set(chosen) : undefined;
  }
  return String(value);
}

/**
 * What the form asks after these answers, and the answers as `holds` compares them. A question looks back only, so one
 * that depends on a hidden one finds no answer. `known` is what is known of the requester.
 */
export function asked<Q extends TAskedQuestion, S extends TAskedSection<Q>>(
  sections: (S & TAskedSection<Q>)[],
  values: TItemValues,
  calendar: TCalendar,
  known: TAllAnswered = new Map()
): { sections: S[]; answers: TAllAnswered } {
  const answers = new Map(known);
  const shown = sections.flatMap((section) => {
    if (!holds(section.only_when, answers, calendar)) return [];
    const questions = section.questions.filter((question) => {
      if (!holds(question.only_when, answers, calendar)) return false;
      const answer = answered(question, values[question.field_id], calendar);
      if (answer !== undefined && question.key) answers.set(question.key, answer);
      return true;
    });
    return [{ ...section, questions }];
  });
  return { sections: shown, answers };
}

const NO_CALENDAR: TCalendar = { today: "", timezone: "UTC", week_starts: 0 };

/** The form with no more than it asks after these answers, and whether something else applies, such as a step. */
export function formAfter(form: TForm, values: TItemValues, known?: TAllAnswered) {
  const calendar = form.calendar ?? NO_CALENDAR;
  const { sections, answers } = asked(form.sections, values, calendar, known);
  return {
    form: { ...form, sections: sections.filter(({ questions }) => questions.length > 0) },
    meets: (tree: TConditionTree | undefined) => holds(tree, answers, calendar),
  };
}
