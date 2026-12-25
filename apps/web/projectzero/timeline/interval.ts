// SPDX-License-Identifier: AGPL-3.0-only

import type { Dates } from "./model";

const DAY = { day: "numeric", month: "short", timeZone: "UTC", calendar: "gregory", numberingSystem: "latn" } as const;

/** "Dec 6 – 12", with the years when they differ, one day when only one is known, and null without any. */
export function intervalText({ start_date: start, target_date: end }: Dates, locale: string): string | null {
  const [from, to] = [start ?? end, end ?? start];
  if (!from || !to) return null;
  const format = new Intl.DateTimeFormat(
    locale,
    from.slice(0, 4) === to.slice(0, 4) ? DAY : { ...DAY, year: "numeric" }
  );
  // Dates that are turned around are shown as they are, because nobody else says so.
  return from <= to
    ? format.formatRange(Date.parse(from), Date.parse(to))
    : `${format.format(Date.parse(from))} – ${format.format(Date.parse(to))}`;
}
