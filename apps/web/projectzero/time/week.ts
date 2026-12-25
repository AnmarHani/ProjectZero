// SPDX-License-Identifier: AGPL-3.0-only

import type { TTimer, TWeek } from "@/projectzero/services/time.service";
import { activeMinutes } from "./duration";

const DAY = 24 * 60 * 60 * 1000;
const at = (day: string) => new Date(`${day}T00:00:00Z`);

/** The first day of the week `weeks` before or after the one that starts on `start`. */
export const shiftWeek = (start: string, weeks: number): string =>
  new Date(at(start).getTime() + weeks * 7 * DAY).toISOString().slice(0, 10);

/** Minutes in a cell of the week, as `1:05`. An empty cell says nothing. */
export const clockOf = (minutes: number): string =>
  minutes > 0 ? `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}` : "";

/** A day at the head of its column: its short name and its number, "Mon 2". */
export const dayHead = (day: string, locale: string): { weekday: string; date: string } => ({
  weekday: new Intl.DateTimeFormat(locale, { weekday: "short", timeZone: "UTC" }).format(at(day)),
  date: new Intl.DateTimeFormat(locale, { day: "numeric", month: "short", timeZone: "UTC" }).format(at(day)),
});

/** The week's seven days in one line, "Nov 2 – 8, 2026". */
export const weekLabel = (days: string[], locale: string): string => {
  const format = new Intl.DateTimeFormat(locale, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  return format.formatRange(at(days[0]), at(days[days.length - 1]));
};

/** Open timers have zero recorded minutes. Add each to its start day, including frozen paused time.
 * Hidden work items share a single anonymous row. Only count timers with a matching open row in this week. */
export function withRunning(week: TWeek, timer: TTimer | undefined, now: number): TWeek {
  if (!timer?.timers.length) return week;
  const byItem = new Map<string | null, number[]>();
  for (const entry of timer.timers) {
    const day = week.days.indexOf(entry.entry_date);
    if (day < 0) continue;
    const id = entry.item?.id ?? null;
    const added = byItem.get(id) ?? week.days.map(() => 0);
    added[day] += activeMinutes(entry, now);
    byItem.set(id, added);
  }
  if (!byItem.size) return week;
  const totals = [...week.totals];
  let total = week.total;
  const rows = week.rows.map((row) => {
    const added = row.running && byItem.get(row.item?.id ?? null);
    if (!added) return row;
    const minutes = row.minutes.map((value, day) => {
      totals[day] += added[day];
      return value + added[day];
    });
    const extra = added.reduce((sum, value) => sum + value, 0);
    total += extra;
    return { ...row, minutes, total: row.total + extra };
  });
  return { ...week, rows, totals, total };
}
