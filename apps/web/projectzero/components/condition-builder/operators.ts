// SPDX-License-Identifier: AGPL-3.0-only

import { isLeaf, lookupOf, notChildOf, propertyKeyOf } from "./tree";
import type { TConditionKind, TConditionProperty, TConditionTree } from "./types";

export const ME_TOKEN = "@me";
export const MY_DEPARTMENT_TOKEN = "@my_department";

/** Plane's people filters accept `@me` and `@my_department`. Sources opt into empty assignees. */
export const PLANE_PEOPLE_KEYS = new Set(["assignee_id", "created_by_id", "subscriber_id", "mention_id"]);
/** Plane's built-in date filters accept `__exact`, `__range`, and `__relative` (no `__gte`/`__lte`/`__isnull`). */
export const PLANE_DATE_KEYS = new Set(["start_date", "target_date", "created_at", "updated_at"]);
/** Plane's built-in option filters accept `__exact` and `__in` (no `__isnull`). */
export const PLANE_OPTION_KEYS = new Set([
  "state_id",
  "state_group",
  "priority",
  "label_id",
  "cycle_id",
  "module_id",
  "project_id",
  "status",
]);

const BUILTIN_DATE_MIN = "1900-01-01";
const BUILTIN_DATE_MAX = "2999-12-31";
const SPAN_PATTERN = /^(past|next):([1-9]\d{0,2}):([dwm])$/;

export const isBuiltinProperty = (key: string): boolean =>
  PLANE_PEOPLE_KEYS.has(key) || PLANE_DATE_KEYS.has(key) || PLANE_OPTION_KEYS.has(key);

export type TRelativeUnit = "d" | "w" | "m";
export type TRelativeSpanValue = { count: number; unit: TRelativeUnit };
export type TConditionDraftValue = string | string[] | boolean | [string, string] | TRelativeSpanValue | null;

export type TOperatorId =
  | "is"
  | "is_not"
  | "is_any_of"
  | "is_none_of"
  | "contains"
  | "does_not_contain"
  | "gt"
  | "gte"
  | "lt"
  | "lte"
  | "between"
  | "is_before"
  | "is_after"
  | "is_empty"
  | "is_not_empty"
  | "rel_today"
  | "rel_yesterday"
  | "rel_tomorrow"
  | "rel_before_today"
  | "rel_after_today"
  | "rel_last"
  | "rel_next"
  | "rel_this_week"
  | "rel_this_month"
  | "rel_this_quarter"
  | "rel_this_year";

export type TOperatorValueKind =
  | "none"
  | "multi_option"
  | "person"
  | "text"
  | "number"
  | "number_range"
  | "date"
  | "date_range"
  | "relative_span"
  | "boolean"
  | "items";

export type TOperatorDef = {
  id: TOperatorId;
  labelKey: string;
  valueKind: TOperatorValueKind;
  defaultValue: TConditionDraftValue;
};

export type TParsedCondition = {
  propertyKey: string;
  operatorId: TOperatorId;
  value: TConditionDraftValue;
};

const FIXED_RELATIVE_WORDS: Partial<Record<TOperatorId, string>> = {
  rel_today: "today",
  rel_yesterday: "yesterday",
  rel_tomorrow: "tomorrow",
  rel_before_today: "before_today",
  rel_after_today: "after_today",
  rel_this_week: "this:w",
  rel_this_month: "this:m",
  rel_this_quarter: "this:q",
  rel_this_year: "this:y",
};

const WORD_TO_OPERATOR = new Map<string, TOperatorId>(
  Object.entries(FIXED_RELATIVE_WORDS).map(([op, word]) => [word as string, op as TOperatorId])
);

const def = (id: TOperatorId, valueKind: TOperatorValueKind, defaultValue: TConditionDraftValue): TOperatorDef => ({
  id,
  labelKey: `pz-filters:operators.${id}`,
  valueKind,
  defaultValue,
});

const EMPTY_OPS: TOperatorDef[] = [def("is_empty", "none", null), def("is_not_empty", "none", null)];

const BASE_OPERATORS: Record<TConditionKind, TOperatorDef[]> = {
  option: [def("is_any_of", "multi_option", []), def("is_none_of", "multi_option", [])],
  options: [def("is_any_of", "multi_option", []), def("is_none_of", "multi_option", [])],
  person: [def("is_any_of", "person", []), def("is_none_of", "person", [])],
  number: [
    def("is", "number", ""),
    def("is_not", "number", ""),
    def("gt", "number", ""),
    def("gte", "number", ""),
    def("lt", "number", ""),
    def("lte", "number", ""),
    def("between", "number_range", ["", ""]),
  ],
  money: [
    def("is", "number", ""),
    def("is_not", "number", ""),
    def("gt", "number", ""),
    def("gte", "number", ""),
    def("lt", "number", ""),
    def("lte", "number", ""),
    def("between", "number_range", ["", ""]),
  ],
  text: [
    def("is", "text", ""),
    def("is_not", "text", ""),
    def("contains", "text", ""),
    def("does_not_contain", "text", ""),
  ],
  long_text: [def("contains", "text", ""), def("does_not_contain", "text", "")],
  date: [
    def("is", "date", ""),
    def("is_before", "date", ""),
    def("is_after", "date", ""),
    def("between", "date_range", ["", ""]),
    def("rel_today", "none", null),
    def("rel_yesterday", "none", null),
    def("rel_tomorrow", "none", null),
    def("rel_before_today", "none", null),
    def("rel_after_today", "none", null),
    def("rel_last", "relative_span", { count: 7, unit: "d" }),
    def("rel_next", "relative_span", { count: 7, unit: "d" }),
    def("rel_this_week", "none", null),
    def("rel_this_month", "none", null),
    def("rel_this_quarter", "none", null),
    def("rel_this_year", "none", null),
  ],
  datetime: [
    def("is", "date", ""),
    def("is_before", "date", ""),
    def("is_after", "date", ""),
    def("between", "date_range", ["", ""]),
    def("rel_today", "none", null),
    def("rel_yesterday", "none", null),
    def("rel_tomorrow", "none", null),
    def("rel_before_today", "none", null),
    def("rel_after_today", "none", null),
    def("rel_last", "relative_span", { count: 7, unit: "d" }),
    def("rel_next", "relative_span", { count: 7, unit: "d" }),
    def("rel_this_week", "none", null),
    def("rel_this_month", "none", null),
    def("rel_this_quarter", "none", null),
    def("rel_this_year", "none", null),
  ],
  checkbox: [def("is", "boolean", true)],
  item: [def("is_any_of", "items", []), def("is_none_of", "items", [])],
  file: [...EMPTY_OPS],
};

/** Valid operators for a property, excluding `isnull` on Plane's built-in properties that reject it. */
export function operatorsFor(property: Pick<TConditionProperty, "key" | "kind" | "allowEmpty">): TOperatorDef[] {
  const base = BASE_OPERATORS[property.kind];
  if (property.key === "assignee_id" && property.allowEmpty) return [...base, ...EMPTY_OPS];
  if (property.kind === "file" || property.kind === "checkbox" || isBuiltinProperty(property.key)) {
    return base;
  }
  return [...base, ...EMPTY_OPS];
}

export function operatorDefFor(
  property: Pick<TConditionProperty, "key" | "kind">,
  operatorId: TOperatorId
): TOperatorDef | undefined {
  return operatorsFor(property).find((item) => item.id === operatorId);
}

/** Shifts a `YYYY-MM-DD` calendar date in UTC so local time zones never cause off-by-one days. */
export function shiftIsoDate(isoDate: string, deltaDays: number): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate.trim());
  if (!match) return isoDate;
  const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]) + deltaDays));
  const year = String(date.getUTCFullYear()).padStart(4, "0");
  const month = String(date.getUTCMonth() + 1).padStart(2, "0");
  const day = String(date.getUTCDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

const isValidDate = (value: unknown): value is string =>
  typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value.trim());

const isValidNumberText = (value: unknown): value is string =>
  typeof value === "string" && value.trim() !== "" && !Number.isNaN(Number(value.trim()));

const isValidSpan = (value: unknown): value is TRelativeSpanValue =>
  value !== null &&
  typeof value === "object" &&
  !Array.isArray(value) &&
  typeof (value as TRelativeSpanValue).count === "number" &&
  Number.isInteger((value as TRelativeSpanValue).count) &&
  (value as TRelativeSpanValue).count >= 1 &&
  (value as TRelativeSpanValue).count <= 999 &&
  ["d", "w", "m"].includes((value as TRelativeSpanValue).unit);

const nonEmptyIds = (value: unknown): string[] =>
  Array.isArray(value) ? value.map((item) => String(item).trim()).filter(Boolean) : [];

/**
 * Serializes a property, operator, and draft value into a valid leaf or `{ not: leaf }`.
 * Returns `null` when the value is still incomplete so callers never send invalid filters.
 */
export function buildCondition(
  property: Pick<TConditionProperty, "key" | "kind">,
  operatorId: TOperatorId,
  value: TConditionDraftValue
): TConditionTree | null {
  const { key } = property;
  const builtin = isBuiltinProperty(key);
  const fixedWord = FIXED_RELATIVE_WORDS[operatorId];
  if (fixedWord) {
    return { [`${key}__relative`]: fixedWord };
  }

  switch (operatorId) {
    case "is_empty":
      return { [`${key}__isnull`]: true };
    case "is_not_empty":
      return { [`${key}__isnull`]: false };
    case "rel_last":
    case "rel_next": {
      if (!isValidSpan(value)) return null;
      const prefix = operatorId === "rel_last" ? "past" : "next";
      return { [`${key}__relative`]: `${prefix}:${value.count}:${value.unit}` };
    }
    case "is_any_of":
    case "is_none_of": {
      const ids = nonEmptyIds(value);
      if (ids.length === 0) return null;
      const hasToken = ids.some((id) => id.startsWith("@"));
      const singleExact = builtin && operatorId === "is_any_of" && ids.length === 1 && !hasToken;
      const leaf: TConditionTree = singleExact ? { [`${key}__exact`]: ids[0] } : { [`${key}__in`]: ids.join(",") };
      return operatorId === "is_none_of" ? { not: leaf } : leaf;
    }
    case "is":
    case "is_not": {
      if (property.kind === "checkbox") {
        if (typeof value !== "boolean") return null;
        return { [`${key}__exact`]: value };
      }
      if (property.kind === "date" || property.kind === "datetime") {
        if (!isValidDate(value)) return null;
        const leaf = { [`${key}__exact`]: value.trim() };
        return operatorId === "is_not" ? { not: leaf } : leaf;
      }
      if (property.kind === "number" || property.kind === "money") {
        if (!isValidNumberText(value)) return null;
        const leaf = { [`${key}__exact`]: value.trim() };
        return operatorId === "is_not" ? { not: leaf } : leaf;
      }
      if (typeof value !== "string" || value.trim() === "") return null;
      const leaf = { [`${key}__exact`]: value.trim() };
      return operatorId === "is_not" ? { not: leaf } : leaf;
    }
    case "contains":
    case "does_not_contain": {
      if (typeof value !== "string" || value.trim() === "") return null;
      const leaf = { [`${key}__icontains`]: value.trim() };
      return operatorId === "does_not_contain" ? { not: leaf } : leaf;
    }
    case "gt":
    case "gte":
    case "lt":
    case "lte": {
      if (!isValidNumberText(value)) return null;
      return { [`${key}__${operatorId}`]: value.trim() };
    }
    case "is_before": {
      if (!isValidDate(value)) return null;
      const prev = shiftIsoDate(value.trim(), -1);
      return builtin ? { [`${key}__range`]: `${BUILTIN_DATE_MIN},${prev}` } : { [`${key}__lte`]: prev };
    }
    case "is_after": {
      if (!isValidDate(value)) return null;
      const next = shiftIsoDate(value.trim(), 1);
      return builtin ? { [`${key}__range`]: `${next},${BUILTIN_DATE_MAX}` } : { [`${key}__gte`]: next };
    }
    case "between": {
      if (!Array.isArray(value) || value.length !== 2) return null;
      const [from, to] = value;
      if (property.kind === "date" || property.kind === "datetime") {
        if (!isValidDate(from) || !isValidDate(to)) return null;
        return { [`${key}__range`]: `${from.trim()},${to.trim()}` };
      }
      if (!isValidNumberText(from) || !isValidNumberText(to)) return null;
      return { [`${key}__range`]: `${from.trim()},${to.trim()}` };
    }
    default:
      return null;
  }
}

const splitList = (raw: string | boolean): string[] => {
  if (typeof raw !== "string") return [];
  return raw
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
};

/** Parses a leaf or `{ not: leaf }` back into the property, operator, and draft value shown in a row. */
export function parseCondition(node: TConditionTree): TParsedCondition | null {
  const inner = notChildOf(node);
  const negated = inner !== null;
  const leaf = inner ?? node;
  if (!isLeaf(leaf)) return null;
  const entries = Object.entries(leaf);
  if (entries.length !== 1) return null;
  const [rawKey, rawValue] = entries[0];
  const propertyKey = propertyKeyOf(rawKey);
  const lookup = lookupOf(rawKey);
  const builtin = isBuiltinProperty(propertyKey);
  const isDateKey = PLANE_DATE_KEYS.has(propertyKey);

  if (lookup === "isnull") {
    const isTrue = rawValue === true || rawValue === "true";
    const wantsEmpty = negated ? !isTrue : isTrue;
    return { propertyKey, operatorId: wantsEmpty ? "is_empty" : "is_not_empty", value: null };
  }

  if (lookup === "relative" && typeof rawValue === "string") {
    const fixed = WORD_TO_OPERATOR.get(rawValue);
    if (fixed) return { propertyKey, operatorId: fixed, value: null };
    const span = SPAN_PATTERN.exec(rawValue);
    if (span) {
      return {
        propertyKey,
        operatorId: span[1] === "past" ? "rel_last" : "rel_next",
        value: { count: Number(span[2]), unit: span[3] as TRelativeUnit },
      };
    }
    return null;
  }

  if (lookup === "icontains" && typeof rawValue === "string") {
    return { propertyKey, operatorId: negated ? "does_not_contain" : "contains", value: rawValue };
  }

  if (lookup === "in") {
    const values = splitList(rawValue);
    return { propertyKey, operatorId: negated ? "is_none_of" : "is_any_of", value: values };
  }

  if (lookup === "range") {
    const [from = "", to = ""] = splitList(rawValue);
    if (builtin && isDateKey) {
      if (from === BUILTIN_DATE_MIN && isValidDate(to)) {
        return { propertyKey, operatorId: "is_before", value: shiftIsoDate(to, 1) };
      }
      if (to === BUILTIN_DATE_MAX && isValidDate(from)) {
        return { propertyKey, operatorId: "is_after", value: shiftIsoDate(from, -1) };
      }
    }
    return { propertyKey, operatorId: "between", value: [from, to] };
  }

  if (lookup === "gt" || lookup === "lt") {
    return { propertyKey, operatorId: lookup, value: String(rawValue) };
  }

  if (lookup === "gte") {
    if (typeof rawValue === "string" && isValidDate(rawValue)) {
      return { propertyKey, operatorId: "is_after", value: shiftIsoDate(rawValue, -1) };
    }
    return { propertyKey, operatorId: "gte", value: String(rawValue) };
  }

  if (lookup === "lte") {
    if (typeof rawValue === "string" && isValidDate(rawValue)) {
      return { propertyKey, operatorId: "is_before", value: shiftIsoDate(rawValue, 1) };
    }
    return { propertyKey, operatorId: "lte", value: String(rawValue) };
  }

  if (lookup === "exact") {
    if (typeof rawValue === "boolean") {
      return { propertyKey, operatorId: "is", value: negated ? !rawValue : rawValue };
    }
    if (PLANE_OPTION_KEYS.has(propertyKey) || PLANE_PEOPLE_KEYS.has(propertyKey)) {
      return { propertyKey, operatorId: negated ? "is_none_of" : "is_any_of", value: splitList(rawValue) };
    }
    return { propertyKey, operatorId: negated ? "is_not" : "is", value: String(rawValue) };
  }

  return null;
}

/** True if a simple leaf condition targets a custom field that Plane's filter row cannot render as a chip. */
export function isSimpleConditionKey(key: string): boolean {
  const lookup = lookupOf(key);
  return lookup === "exact" || lookup === "in" || lookup === "range";
}
