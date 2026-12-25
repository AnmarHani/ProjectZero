// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TValue } from "./types";

// Calendar slots are whole local dates supplied by the API. UTC arithmetic keeps those labels stable across time zones.
export function calendarMonth(from: string, locale: string) {
  const first = new Date(`${from}T00:00:00Z`);
  const date = (offset: number, day = 1) =>
    new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + offset, day));
  const format = (options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(locale, { timeZone: "UTC", calendar: "gregory", numberingSystem: "latn", ...options });
  const fullDate = format({ dateStyle: "long" });
  const weekday = format({ weekday: "short" });
  const start = first.getUTCDay();
  return {
    label: format({ month: "long", year: "numeric" }).format(first),
    previous: date(-1).toISOString().slice(0, 7),
    next: date(1).toISOString().slice(0, 7),
    weekdays: Array.from({ length: 7 }, (_, index) => weekday.format(date(0, index + 1 - start))),
    start,
    days: Array.from({ length: date(1, 0).getUTCDate() }, (_, index) => {
      const day = date(0, index + 1);
      return { key: day.toISOString().slice(0, 10), name: fullDate.format(day) };
    }),
  };
}

export function goalRatio(value: TValue, target: number | null | undefined): number | null {
  if (!target || target <= 0 || value == null || value === "") return null;
  const ratio = Number(value) / target;
  return Number.isFinite(ratio) ? ratio : null;
}
