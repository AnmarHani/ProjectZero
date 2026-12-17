// SPDX-License-Identifier: AGPL-3.0-only

import { differenceInCalendarDays, format, setDefaultOptions } from "date-fns";
import { ar } from "date-fns/locale/ar";

/** Plane writes every date with date-fns and names no language. The default one is set here. */
export function setDateLanguage(language: string): void {
  // The first day of the week is the person's own setting, so the Arabic locale does not bring its Saturday.
  const locale = language === "ar" ? { ...ar, options: { ...ar.options, weekStartsOn: 0 as const } } : undefined;
  setDefaultOptions({ locale });
}

/** A moment, in the time zone of the reader's device as everywhere in Plane. */
export const dateAndTime = (time: string): string => format(new Date(time), "PP p");

/** A day in a sentence, such as "Tue, Dec 15". */
export const dayText = (time: string, locale: string): string =>
  new Intl.DateTimeFormat(locale, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: new Date(time).getFullYear() === new Date().getFullYear() ? undefined : "numeric",
    numberingSystem: "latn",
  }).format(new Date(time));

/** How many midnights have passed since then. */
export const daysSince = (time: string): number => Math.max(0, differenceInCalendarDays(new Date(), new Date(time)));

/** The end of "since …": "today", a day of the last week by its name, or a date. */
export function sinceText(time: string, locale: string): string {
  const days = daysSince(time);
  if (days === 0) return new Intl.RelativeTimeFormat(locale, { numeric: "auto" }).format(0, "day");
  return days < 7 ? new Intl.DateTimeFormat(locale, { weekday: "long" }).format(new Date(time)) : dayText(time, locale);
}
