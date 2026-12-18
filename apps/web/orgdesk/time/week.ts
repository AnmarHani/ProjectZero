// SPDX-License-Identifier: AGPL-3.0-only

import type { TTimer, TWeek } from "@/orgdesk/services/time.service";
import { elapsed } from "./duration";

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

/**
 * The week with the running timer's time so far. The server counts a running timer as 0 minutes until it stops,
 * on the day it started.
 */
export const withRunning = (week: TWeek, timer: TTimer | undefined, now: number): TWeek => {
  const running = timer?.running;
  const column = running ? week.days.indexOf(running.entry_date) : -1;
  if (!running?.started_at || column < 0) return week;
  const extra = elapsed(running.started_at, now);
  const rows = week.rows.map((row) =>
    row.running && row.item?.id === running.item_id
      ? {
          ...row,
          minutes: row.minutes.map((minutes, index) => (index === column ? minutes + extra : minutes)),
          total: row.total + extra,
        }
      : row
  );
  if (rows.every((row, index) => row === week.rows[index])) return week;
  return {
    ...week,
    rows,
    totals: week.totals.map((minutes, index) => (index === column ? minutes + extra : minutes)),
    total: week.total + extra,
  };
};
