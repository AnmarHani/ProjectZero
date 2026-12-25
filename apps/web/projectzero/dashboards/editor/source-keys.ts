// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { storedType } from "@/projectzero/fields/types";
import type { TField } from "@/projectzero/fields/types";
import ar from "@/projectzero/i18n/ar/dashboards.json";
import en from "@/projectzero/i18n/en/dashboards.json";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { BUILTIN_DATES, BUILTIN_GROUPS, BUILTIN_MEASURES, supportsCustomKeys } from "./spec";
import type { TSource } from "./spec";

/** A field as `/api/pz/fields/` returns it, including computed formula fields. */
export type TDashboardField = TField;
export { storedType };

export type TSourceKey = {
  key: string;
  label: string;
  isDate: boolean;
  isCustom: boolean;
  unit?: string | null;
};

export type TSourceKeys = {
  groups: TSourceKey[];
  dates: TSourceKey[];
  measures: TSourceKey[];
};

const CUSTOM_MEASURE_TYPES = new Set(["number", "money", "rating", "progress"]);
const CUSTOM_GROUP_TYPES = new Set(["dropdown", "labels", "person", "checkbox", "rating"]);
const CUSTOM_DATE_TYPES = new Set(["date", "datetime"]);

const MEASURE_UNITS: Record<string, string> = {
  time_to_complete_hours: "hours",
  age_days: "days",
  estimated_hours: "hours",
  logged_hours: "hours",
  status_hours: "hours",
  meeting_hours: "hours",
  free_hours: "hours",
  booked_hours: "hours",
  waiting_hours: "hours",
  approval_elapsed_hours: "hours",
  approval_wait_hours: "hours",
  approved_hours: "hours",
  time_to_resolve_hours: "hours",
  time_to_open_hours: "hours",
};

const textsOf = (locale: string) => (locale === "ar" ? ar : en);

const currencyOf = (field: Pick<TDashboardField, "type" | "config">): string | null => {
  if (field.type === "formula") {
    const [, currency] = String(field.config?.result_type ?? "").split(":");
    return currency || null;
  }
  return field.config?.currency || null;
};

/**
 * Available group, date, and measure keys for a dashboard card source.
 * Built-in keys come first (exact match with the server), followed by visible custom fields that fit each slot.
 */
export function sourceKeys(source: TSource, fields: readonly TDashboardField[], locale = "en"): TSourceKeys {
  const keyLabels = textsOf(locale).editor.keys as Record<string, string>;

  const groups: TSourceKey[] = BUILTIN_GROUPS[source].map((key) => ({
    key,
    label: keyLabels[key] ?? key,
    isDate: false,
    isCustom: false,
  }));

  const dates: TSourceKey[] = BUILTIN_DATES[source].map((key) => ({
    key,
    label: keyLabels[key] ?? key,
    isDate: true,
    isCustom: false,
  }));

  const measures: TSourceKey[] = BUILTIN_MEASURES[source].map((key) => ({
    key,
    label: keyLabels[key] ?? key,
    isDate: false,
    isCustom: false,
    unit: MEASURE_UNITS[key] ?? null,
  }));

  if (!supportsCustomKeys(source)) return { groups: [...groups, ...dates], dates, measures };
  for (const field of fields) {
    if (field.hidden_at) continue;
    const stored = storedType(field);
    if (!stored) continue;
    const name = inLanguage(field.name, locale);
    if (CUSTOM_MEASURE_TYPES.has(stored)) {
      measures.push({
        key: field.key,
        label: name,
        isDate: false,
        isCustom: true,
        unit: stored === "money" ? currencyOf(field) : null,
      });
    }
    if (CUSTOM_GROUP_TYPES.has(stored)) {
      groups.push({ key: field.key, label: name, isDate: false, isCustom: true });
    } else if (CUSTOM_DATE_TYPES.has(stored)) {
      const entry: TSourceKey = { key: field.key, label: name, isDate: true, isCustom: true };
      dates.push(entry);
      groups.push(entry);
    }
  }

  return { groups: [...groups, ...dates.filter((item) => !item.isCustom)], dates, measures };
}
