// SPDX-License-Identifier: AGPL-3.0-only

import type { TRepeat } from "@/projectzero/services/personal-task.service";

export const REPEAT_UNITS: TRepeat["unit"][] = ["day", "week", "month", "year"];

export type TTime = { value: string; minutes: number };

/** Every half hour of a day. */
export const TIMES: TTime[] = Array.from({ length: 48 }, (_, half) => ({
  value: String(half * 30),
  minutes: half * 30,
}));

export const minutesOf = (moment: Date) => moment.getHours() * 60 + moment.getMinutes();

export const at = (day: Date, minutes: number) =>
  new Date(day.getFullYear(), day.getMonth(), day.getDate(), 0, minutes);

/** The times that are still to come on this day. */
export const timesLeft = (day: Date, now: Date) => TIMES.filter(({ minutes }) => at(day, minutes) > now);

/**
 * When to remind on another day: at the same time as before, or at nine, or at the next half hour if that is over.
 * Nothing when the day has no half hour left.
 */
export function remindOn(day: Date, before: Date | null, now: Date): Date | undefined {
  const wanted = at(day, before ? minutesOf(before) : 9 * 60);
  if (wanted > now) return wanted;
  const [next] = timesLeft(day, now);
  return next && at(day, next.minutes);
}

/** The days of a week from the person's first one, as the server counts them: 0 is Monday. */
export const weekFrom = (startOfTheWeek: number) => Array.from({ length: 7 }, (_, n) => (startOfTheWeek + 6 + n) % 7);

/** 1 January 2024 was a Monday. */
export const dayName = (day: number, locale: string, weekday: "narrow" | "short" | "long") =>
  new Intl.DateTimeFormat(locale, { weekday }).format(new Date(2024, 0, 1 + day));

export const listOf = (words: string[], locale: string) =>
  new Intl.ListFormat(locale, { type: "conjunction" }).format(words);

/** The hour as people read it in this language, such as "9:30 AM". */
export const timeText = (moment: Date, locale: string) =>
  new Intl.DateTimeFormat(locale, { hour: "numeric", minute: "2-digit", numberingSystem: "latn" }).format(moment);

/** The same frequency and weekday sentence for a reminder and a template schedule. */
export function repeatWords(
  { unit, every, days }: TRepeat,
  locale: string,
  weekStart: number,
  t: (key: string, params: Record<string, unknown>) => string
) {
  const often = t(`pz-personal:repeat.every_${unit}`, { n: every });
  if (!days?.length) return often;
  const inOrder = weekFrom(weekStart).filter((day) => days.includes(day));
  const names = inOrder.map((day) => dayName(day, locale, "long"));
  return t("pz-personal:repeat.on", { often, days: listOf(names, locale) });
}
