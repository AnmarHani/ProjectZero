// SPDX-License-Identifier: AGPL-3.0-only

import { ISSUE_PRIORITIES } from "@plane/constants";
import type { TFormQuestion } from "@/orgdesk/components/forms/types";
import type { TFieldType } from "@/orgdesk/fields/types";
import type { TPayload, TPlanProblem, TVariable, TVariableType } from "@/orgdesk/services/template.service";

/** The input of the custom fields that takes each kind of variable. */
const INPUT: Record<TVariableType, TFieldType> = {
  text: "text",
  long_text: "long_text",
  number: "number",
  money: "money",
  date: "date",
  person: "person",
  choice: "dropdown",
  yes_no: "checkbox",
};

const both = (names: { en?: string; ar?: string } | undefined) => ({ en: names?.en ?? "", ar: names?.ar ?? "" });

/**
 * A variable as a question of a form, so that it is filled in with Plane's own inputs. A choice among a field's
 * options is typed: the server matches the text to an option when the work item is made.
 */
export function questionOf(variable: TVariable, priorityName: (key: string) => string): TFormQuestion {
  const fromField = variable.type === "choice" && typeof variable.options_from === "object";
  const options =
    variable.options_from === "priority"
      ? ISSUE_PRIORITIES.map(({ key }) => ({ id: key, label: { en: priorityName(key), ar: priorityName(key) } }))
      : (variable.options ?? []).map((option) => ({ id: option.key, label: both(option.name) }));
  return {
    field_id: variable.key,
    type: fromField ? "text" : INPUT[variable.type],
    label: both(variable.name),
    help: both(variable.help),
    required: !!variable.required,
    options,
    config: variable.currency ? { currency: variable.currency } : undefined,
  };
}

/** The answers a person starts with: what the template gives, and the one using it where it says so. */
export function startValues(variables: TVariable[], me: string | undefined): Record<string, unknown> {
  const values: Record<string, unknown> = {};
  for (const variable of variables) {
    const given = variable.default;
    if (given === undefined || given === null) continue;
    if (variable.type === "person") {
      if (me && typeof given === "object" && (given as { role?: string }).role === "creator") values[variable.key] = me;
    } else if (variable.type !== "date") values[variable.key] = given;
  }
  return values;
}

/** The rule of a date that is worked out until the person chooses one. */
export const dateRuleOf = (variable: TVariable): string | null => {
  const given = variable.default as { rule?: unknown } | null | undefined;
  return variable.type === "date" && typeof given?.rule === "string" ? given.rule : null;
};

const START = /\bSTART\b/;

function readsStart(value: unknown): boolean {
  if (typeof value === "string") return START.test(value);
  if (Array.isArray(value)) return value.some(readsStart);
  if (value && typeof value === "object") return Object.values(value).some(readsStart);
  return false;
}

/** Whether a date of the template is counted from the start date, which is then asked for. */
export const usesStart = (payload: TPayload): boolean =>
  readsStart([payload.items, payload.cycles, payload.modules, payload.variables.map((one) => one.default)]);

/** What is wrong with a variable's answer, in the server's words. */
export const problemOf = (problems: TPlanProblem[], key: string): string | undefined =>
  problems.find(({ at }) => at === `var:${key}`)?.message;

/** Answers that say nothing are not sent, so that a required one is missing rather than wrong. */
export function filled(values: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(values).filter(([, value]) => value !== undefined && value !== null && value !== "")
  );
}
