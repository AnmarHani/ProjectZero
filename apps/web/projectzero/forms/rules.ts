// SPDX-License-Identifier: AGPL-3.0-only

import type { TCondition, TItem, TRule, TValue, TValues } from "./types";

/* The same rules as on the server (`forms/rules.py`), which has the last word. Both are tested with the cases in
   `tests/form_rules.json`. */

type TSeen = Map<string, { type: TItem["type"]; value: TValue }>;

/** Whether this is an answer at all. False and 0 are. */
export const isGiven = (value: TValue | null | undefined): value is TValue => {
  if (value === undefined || value === null || value === "") return false;
  if (typeof value === "object") return Object.keys(value).length > 0;
  return true;
};

const CHOICES = new Set(["choice", "choices", "dropdown"]);

function isMet({ question, op, value: wanted }: TCondition, seen: TSeen): boolean {
  const answer = seen.get(question);
  if (op === "answered") return !!answer;
  if (op === "empty") return !answer;
  if (op === "is_not") return !isMet({ question, op: "is", value: wanted }, seen);
  if (!answer || wanted === null) return false;
  const { type, value } = answer;
  if (CHOICES.has(type)) {
    const chosen = Array.isArray(value) ? value : [value];
    return chosen.some((one) => Array.isArray(wanted) && wanted.includes(typeof one === "string" ? one : "other"));
  }
  if (typeof value === "string") {
    const [text, other] = [value.trim().toLowerCase(), String(wanted).trim().toLowerCase()];
    if (op === "is") return text === other;
    if (op === "contains") return text.includes(other);
    return op === "at_least" ? text >= other : text <= other;
  }
  if (op === "is") return value === wanted;
  if (typeof value !== "number" || typeof wanted !== "number") return false;
  return op === "at_least" ? value >= wanted : value <= wanted;
}

const holds = (rule: TRule | null | undefined, seen: TSeen) =>
  !rule ||
  (rule.match === "all"
    ? rule.conditions.every((one) => isMet(one, seen))
    : rule.conditions.some((one) => isMet(one, seen)));

/**
 * The sections and questions that these answers lead to, in order. An answer to a question that is itself hidden counts
 * for nothing.
 */
export function shownItems(items: TItem[], values: TValues): TItem[] {
  const found: TItem[] = [];
  const seen: TSeen = new Map();
  let isSectionShown = true;
  for (const item of items) {
    const fits = holds(item.show_if, seen);
    if (item.type === "section") isSectionShown = fits;
    if (!fits || !isSectionShown) continue;
    found.push(item);
    const value = values[item.id];
    if (isGiven(value)) seen.set(item.id, { type: item.type, value });
    if (item.end_if && holds(item.end_if, seen)) break;
  }
  return found;
}
