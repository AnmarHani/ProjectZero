// SPDX-License-Identifier: AGPL-3.0-only

const gregory = { numberingSystem: "latn", calendar: "gregory" } as const;

const MOMENT = {
  ...gregory,
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "numeric",
  minute: "2-digit",
} as const;

/** "Tue, 19 Jan 2027, 10:00" in the reader's own time zone. */
export const momentText = (time: string, locale: string, timeZone: string): string =>
  new Intl.DateTimeFormat(locale, { ...MOMENT, timeZone }).format(new Date(time));

/** "Tue, 19 Jan 2027, 10:00 to 10:30", or both moments in full when the days differ. */
export const rangeText = (start: string, end: string, locale: string, timeZone: string): string =>
  new Intl.DateTimeFormat(locale, { ...MOMENT, timeZone }).formatRange(new Date(start), new Date(end));

/** "19 Jan 2027", the day in the reader's own time zone. */
export const dayText = (time: string, locale: string, timeZone: string): string =>
  new Intl.DateTimeFormat(locale, { ...gregory, day: "numeric", month: "short", year: "numeric", timeZone }).format(
    new Date(time)
  );

/** "10:00", the time of day in the reader's own time zone. */
export const clockText = (time: string, locale: string, timeZone: string): string =>
  new Intl.DateTimeFormat(locale, { ...gregory, hour: "numeric", minute: "2-digit", timeZone }).format(new Date(time));
