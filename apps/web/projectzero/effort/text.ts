// SPDX-License-Identifier: AGPL-3.0-only

/** The most that the server keeps: 10,000 hours. */
export const MOST_MINUTES = 600_000;

const UNITS = {
  d: ["d", "day", "days", "ي", "يوم", "يومان", "يومين", "أيام", "ايام"],
  h: ["h", "hr", "hrs", "hour", "hours", "س", "ساعة", "ساعتان", "ساعتين", "ساعات"],
  m: ["m", "min", "mins", "minute", "minutes", "د", "دقيقة", "دقيقتان", "دقيقتين", "دقائق"],
};
type TUnit = keyof typeof UNITS;
const PART = /(\d+(?:[.,٫]\d+)?)\s*(\p{L}*)/gu;

const unitOf = (word: string) => (Object.keys(UNITS) as TUnit[]).find((unit) => UNITS[unit].includes(word));

/**
 * The minutes of "4h", "1d 2h", "90 min" or, without a unit, of a number of hours. Nothing is 0, and null is what
 * cannot be read. The import reads the cells of a file in the same way.
 */
export const parseEffort = (typed: string, minutesADay: number): number | null => {
  const text = typed
    .trim()
    .toLowerCase()
    .replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) & 15));
  if (!text) return 0;
  const parts = [...text.matchAll(PART)];
  if (!parts.length || text.replace(PART, "").replace(/[\s،,و]/g, "")) return null;
  let minutes = 0;
  for (const [, amount, word] of parts) {
    const unit = word ? unitOf(word) : parts.length === 1 ? "h" : undefined;
    if (!unit) return null;
    minutes += Number(amount.replace(/[,٫]/, ".")) * { d: minutesADay, h: 60, m: 1 }[unit];
  }
  return minutes <= MOST_MINUTES ? Math.round(minutes) : null;
};

/** What a number of minutes is written with, such as 1 day and 2 hours. */
export const effortParts = (minutes: number, minutesADay: number): [TUnit, number][] => {
  const days = Math.floor(minutes / minutesADay);
  const rest = minutes - days * minutesADay;
  const all: [TUnit, number][] = [
    ["d", days],
    ["h", Math.floor(rest / 60)],
    ["m", rest % 60],
  ];
  return all.filter(([, count]) => count > 0);
};
