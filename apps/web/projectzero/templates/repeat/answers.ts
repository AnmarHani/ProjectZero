// SPDX-License-Identifier: AGPL-3.0-only

import type { TScheduleValue, TVariable } from "../../services/template.service";
import { filled, startValues } from "../variables";

/** The answers of a schedule as the dialog holds them: a value for each variable, and a rule for each date. */
export type TScheduleAnswers = { values: Record<string, unknown>; rules: Record<string, string> };

/** What the dialog starts with: the schedule's own answers, or else what the template gives. */
export function answersOf(
  variables: TVariable[],
  given: Record<string, TScheduleValue> | null,
  me: string | undefined
): TScheduleAnswers {
  if (!given) return { values: startValues(variables, me), rules: {} };
  const values: Record<string, unknown> = {};
  const rules: Record<string, string> = {};
  for (const [key, entry] of Object.entries(given)) {
    if ("rule" in entry) rules[key] = entry.rule;
    else values[key] = entry.value;
  }
  return { values, rules };
}

/** The answers as the server takes them: a date with a rule is counted from each start; an empty answer is not sent. */
export function payloadOf(variables: TVariable[], answers: TScheduleAnswers): Record<string, TScheduleValue> {
  const dates = new Set(variables.filter(({ type }) => type === "date").map(({ key }) => key));
  const sent: Record<string, TScheduleValue> = {};
  for (const [key, value] of Object.entries(filled(answers.values))) sent[key] = { value };
  for (const [key, rule] of Object.entries(answers.rules))
    if (dates.has(key) && rule.trim()) sent[key] = { rule: rule.trim() };
  return sent;
}

/** A date uses one source. Switching to the other drops the previous answer so an invisible value can never win. */
export function changeDateSource(answers: TScheduleAnswers, key: string, fixed: boolean): TScheduleAnswers {
  const values = { ...answers.values };
  const rules = { ...answers.rules };
  delete values[key];
  delete rules[key];
  if (fixed) values[key] = null;
  return { values, rules };
}
