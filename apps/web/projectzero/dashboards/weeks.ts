// SPDX-License-Identifier: AGPL-3.0-only

/** Whole days of the organization, as the server sends them. UTC keeps them the same in every time zone. */
const dayOf = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / 86_400_000;
const isoOf = (day: number) => new Date(day * 86_400_000).toISOString().slice(0, 10);

export type TSpan = { start: number; width: number; startsBefore: boolean; endsAfter: boolean };

/** Where a stretch of days lies in the shown ones, as parts of the width from 0 to 1. Both ends are included. */
export function spanIn(from: string, to: string, start: string, end: string): TSpan {
  const first = dayOf(from);
  const days = dayOf(to) - first + 1;
  const begins = Math.max(dayOf(start), first);
  const ends = Math.min(dayOf(end), dayOf(to));
  return {
    start: (begins - first) / days,
    width: Math.max(0, ends - begins + 1) / days,
    startsBefore: dayOf(start) < first,
    endsAfter: dayOf(end) > dayOf(to),
  };
}

/** The first day of every week between two days, or of every month when that is too many. */
export function ticksOf(from: string, to: string, most: number): string[] {
  const first = dayOf(from);
  const last = dayOf(to);
  const weeks = Math.ceil((last - first + 1) / 7);
  const every = [1, 2, 4, 8, 13].find((step) => weeks / step <= most) ?? 26;
  return Array.from({ length: Math.ceil(weeks / every) }, (_, index) => isoOf(first + index * every * 7));
}
