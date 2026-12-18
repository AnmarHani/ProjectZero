// SPDX-License-Identifier: AGPL-3.0-only

/** The most that one entry by hand can hold: a day. */
export const MOST_MINUTES = 24 * 60;
export const MOST_NOTE = 1000;

/** 125 minutes are 2 hours and 5 minutes. */
export const parts = (minutes: number): { hours: number; minutes: number } => ({
  hours: Math.floor(minutes / 60),
  minutes: minutes % 60,
});

/** The text key and values that say a duration: "2 h 5 min", "2 h", "5 min". */
export const durationKey = (total: number): [string, { hours: number; minutes: number }] => {
  const { hours, minutes } = parts(Math.max(0, Math.round(total)));
  const key = hours && minutes ? "hours_minutes" : hours ? "hours" : "minutes";
  return [`od-time:duration.${key}`, { hours, minutes }];
};

/** A box's text as a whole number; an empty box is 0. */
const whole = (text: string) => {
  const trimmed = text.trim();
  if (!trimmed) return 0;
  return /^\d+$/.test(trimmed) ? Number(trimmed) : null;
};

/** What the two boxes "hours" and "minutes" hold, in minutes. Null when either is not a whole number from 0 up. */
export const minutesFrom = (hours: string, minutes: string): number | null => {
  const [h, m] = [whole(hours), whole(minutes)];
  return h === null || m === null ? null : h * 60 + m;
};

/** Whole minutes since a timer started, never less than 0. */
export const elapsed = (startedAt: string, now: number): number =>
  Math.max(0, Math.floor((now - new Date(startedAt).getTime()) / 60_000));

/** The day it is now in a time zone, as `2026-12-18`. */
export const todayIn = (timeZone: string, now = new Date()): string => {
  try {
    return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(
      now
    );
  } catch {
    return now.toISOString().slice(0, 10);
  }
};
