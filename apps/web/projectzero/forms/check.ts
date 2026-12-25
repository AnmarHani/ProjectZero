// SPDX-License-Identifier: AGPL-3.0-only

import { isGiven, shownItems } from "./rules";
import type { TItem, TValue, TValues } from "./types";

/* What the server would refuse, said beside the question before anything is sent. The codes are those of
   `forms/values.py`, which looks at everything again. */

const LETTERS: Record<string, RegExp> = {
  letters: /^[\p{L}\p{M} '’-]*$/u,
  digits: /^[\p{N} '’-]*$/u,
  letters_digits: /^[\p{L}\p{M}\p{N} '’-]*$/u,
};
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@.]+$/;
const MOST_TEXT = 64 * 1024;
const MOST_SHORT = 1000;
const MOST_OTHER = 500;

function ofText(item: TItem, value: string): string | null {
  const length = [...value.trim()].length;
  if (length > (item.longest ?? (item.type === "short_text" ? MOST_SHORT : MOST_TEXT))) return "too_long";
  if (length < (item.shortest ?? 0)) return "too_short";
  return item.pattern && !LETTERS[item.pattern].test(value) ? item.pattern : null;
}

function isLink(value: string) {
  try {
    const { protocol, hostname } = new URL(value);
    return (protocol === "https:" || protocol === "http:") && (hostname.includes(".") || hostname === "localhost");
  } catch {
    return false;
  }
}

function ofRange(item: TItem, value: number | string, [low, high]: [string, string]): string | null {
  if (item.low !== null && item.low !== undefined && value < item.low) return low;
  return item.high !== null && item.high !== undefined && value > item.high ? high : null;
}

function ofChoices(item: TItem, value: TValue): string | null {
  const chosen = Array.isArray(value) ? value : [value];
  for (const one of chosen)
    if (typeof one === "object" && "other" in one) {
      if (!String(one.other).trim()) return "other";
      if (String(one.other).length > MOST_OTHER) return "too_long";
    }
  if (item.type !== "choices") return null;
  if (item.low && chosen.length < Number(item.low)) return "too_few";
  return item.high && chosen.length > Number(item.high) ? "too_many" : null;
}

/** What is wrong with this answer, or null. */
export function wrongWith(item: TItem, value: TValue | undefined): string | null {
  if (!isGiven(value) || (typeof value === "string" && !value.trim())) return item.required ? "required" : null;
  switch (item.type) {
    case "short_text":
    case "long_text":
      return ofText(item, value as string);
    case "choice":
    case "dropdown":
    case "choices":
      return ofChoices(item, value);
    case "number":
      if (typeof value !== "number" || !Number.isFinite(value) || Math.abs(value) > 1e15) return "number";
      return item.whole && !Number.isInteger(value) ? "whole" : ofRange(item, value, ["too_small", "too_large"]);
    case "date":
      return ofRange(item, value as string, ["too_early", "too_late"]);
    case "ranking":
      return (value as string[]).length < (item.options?.length ?? 0) ? "order" : null;
    case "table":
      return item.required && Object.keys(value).length < (item.rows?.length ?? 0) ? "rows" : null;
    case "email":
      return EMAIL.test((value as string).trim()) ? null : "email";
    case "phone":
      return /^\+?[\d\s()./-]{5,30}$/.test((value as string).trim()) ? null : "phone";
    case "link":
      return isLink((value as string).trim()) ? null : "link";
    default:
      return null;
  }
}

/** Every question that is shown and not in order: `{id: code}`, in the order of the form. */
export function wrongIn(items: TItem[], values: TValues): Record<string, string> {
  const found: Record<string, string> = {};
  for (const item of shownItems(items, values)) {
    const code = item.type === "section" ? null : wrongWith(item, values[item.id]);
    if (code) found[item.id] = code;
  }
  return found;
}

/** What is sent: only answers to questions that are shown. */
export const toSend = (items: TItem[], values: TValues): TValues =>
  Object.fromEntries(
    shownItems(items, values).flatMap(({ id }) => {
      const value = values[id];
      return isGiven(value) ? [[id, value]] : [];
    })
  );
