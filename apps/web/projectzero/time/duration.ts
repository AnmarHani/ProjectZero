// SPDX-License-Identifier: AGPL-3.0-only

import type { TTimeEntry } from "@/projectzero/services/time.service";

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
  return [`pz-time:duration.${key}`, { hours, minutes }];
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

type TimerTimes = Pick<TTimeEntry, "started_at" | "paused_at" | "paused_seconds" | "ended_at">;

export const isOpenTimer = (entry: Pick<TimerTimes, "started_at" | "ended_at">) =>
  !!entry.started_at && !entry.ended_at;

/** Freeze during a pause and at the 12-hour limit, even if the next server refresh is still pending. */
export function activeSeconds(entry: TimerTimes, now: number) {
  if (!entry.started_at) return 0;
  const end = entry.ended_at ?? entry.paused_at;
  const elapsed = ((end ? Date.parse(end) : now) - Date.parse(entry.started_at)) / 1000;
  return Math.min(12 * 3600, Math.max(0, Math.floor(elapsed - entry.paused_seconds)));
}

export const activeMinutes = (entry: TimerTimes, now: number) => Math.floor(activeSeconds(entry, now) / 60);

export function timerClock(entry: TimerTimes, now: number) {
  const seconds = activeSeconds(entry, now);
  return [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
    .map((value) => String(value).padStart(2, "0"))
    .join(":");
}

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
