// SPDX-License-Identifier: AGPL-3.0-only

import { sortBy } from "lodash-es";
import { ALL_ISSUES } from "@plane/constants";
import ar from "@/projectzero/i18n/ar/filters.json";
import en from "@/projectzero/i18n/en/filters.json";
import { isFieldKey } from "../field-columns/keys";

export const DUE_DATE_BUCKETS = ["day", "week", "month", "year"] as const;
export type TDueDateBucket = (typeof DUE_DATE_BUCKETS)[number];
export type TDueDateGroupKey = `target_date:${TDueDateBucket}`;

const DUE_DATE_KEY_PATTERN = /^target_date:(day|week|month|year)$/;
const ISO_DAY_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/;
const ISO_MONTH_PATTERN = /^(\d{4})-(\d{2})$/;
const ISO_YEAR_PATTERN = /^(\d{4})$/;
const NONE = "None";

export const dueDateGroupKeyOf = (bucket: TDueDateBucket): TDueDateGroupKey => `target_date:${bucket}`;

export const isDueDateGroupKey = (key: string | null | undefined): key is TDueDateGroupKey =>
  Boolean(key && DUE_DATE_KEY_PATTERN.test(key));

export const dueDateBucketOf = (key: string | null | undefined): TDueDateBucket | undefined => {
  const match = key ? DUE_DATE_KEY_PATTERN.exec(key) : null;
  return match ? (match[1] as TDueDateBucket) : undefined;
};

/** Keys handled by ProjectZero's P7 grouping hooks on the server (`customproperty_<id>` or `target_date:*`). */
export const isServerGroupKey = (key: string | null | undefined): boolean =>
  Boolean(key && (key === "team" || isFieldKey(key) || isDueDateGroupKey(key)));

/** True when `a` and `b` represent the same grouping dimension (including any two `target_date:*` granularities). */
export const areSameGroupFamily = (a: string | null | undefined, b: string | null | undefined): boolean => {
  if (!a || !b) return false;
  if (isDueDateGroupKey(a) && isDueDateGroupKey(b)) return true;
  return a === b;
};

/**
 * Display filter update when changing `group_by`: clears `sub_group_by` when `group_by` is set to `null`
 * or collides with the current `sub_group_by` dimension (including any `target_date:*` pair).
 */
export function nextGroupUpdate<T extends string | null>(
  nextGroupBy: T,
  currentSubGroupBy: string | null | undefined
): { group_by: T; sub_group_by?: null } {
  if (nextGroupBy === null || areSameGroupFamily(nextGroupBy, currentSubGroupBy)) {
    return { group_by: nextGroupBy, sub_group_by: null };
  }
  return { group_by: nextGroupBy };
}

/** Order ISO due-date bucket keys chronologically, keeping `"None"` last even when empty. */
export function orderedDueDateGroups(keys: string[]): string[] {
  const held = sortBy(keys.filter((key) => key !== NONE && key !== ALL_ISSUES));
  return [...held, NONE];
}

const parseUtcDay = (value: string): Date | undefined => {
  const match = ISO_DAY_PATTERN.exec(value);
  if (!match) return undefined;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) return undefined;
  return date;
};

const baseFormat = {
  numberingSystem: "latn",
  calendar: "gregory",
  timeZone: "UTC",
} as const;

/** Localized heading for a due-date bucket key (`YYYY-MM-DD`, `YYYY-MM`, `YYYY`, or `"None"`). */
export function formatDueDateBucket(bucket: TDueDateBucket, value: string, locale: string): string {
  const texts = locale.startsWith("ar") ? ar : en;
  if (value === NONE) return texts.due_date_none;
  switch (bucket) {
    case "day": {
      const start = parseUtcDay(value);
      if (!start) return value;
      return new Intl.DateTimeFormat(locale, {
        ...baseFormat,
        weekday: "short",
        year: "numeric",
        month: "short",
        day: "numeric",
      }).format(start);
    }
    case "week": {
      const start = parseUtcDay(value);
      if (!start) return value;
      const end = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth(), start.getUTCDate() + 6));
      return new Intl.DateTimeFormat(locale, {
        ...baseFormat,
        year: "numeric",
        month: "short",
        day: "numeric",
      }).formatRange(start, end);
    }
    case "month": {
      const match = ISO_MONTH_PATTERN.exec(value);
      if (!match) return value;
      const year = Number(match[1]);
      const month = Number(match[2]);
      if (month < 1 || month > 12) return value;
      return new Intl.DateTimeFormat(locale, {
        ...baseFormat,
        year: "numeric",
        month: "long",
      }).format(new Date(Date.UTC(year, month - 1, 1)));
    }
    case "year": {
      const match = ISO_YEAR_PATTERN.exec(value);
      if (!match) return value;
      return new Intl.DateTimeFormat(locale, {
        ...baseFormat,
        year: "numeric",
      }).format(new Date(Date.UTC(Number(match[1]), 0, 1)));
    }
  }
}

/** Stable key for a nested List sub-group cell, distinct from Kanban's flat sub-group collapse keys. */
export const nestedSubGroupKey = (groupId: string, subGroupId: string): string => `list:${groupId}:${subGroupId}`;
