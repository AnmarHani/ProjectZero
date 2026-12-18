// SPDX-License-Identifier: AGPL-3.0-only

import { decimalsOf } from "@/orgdesk/fields/format";
import ar from "@/orgdesk/i18n/ar/dashboards.json";
import en from "@/orgdesk/i18n/en/dashboards.json";
import type { TCardResult, TCardSpec, TResultGroup, TUnit, TValue } from "./types";

/** Groups a chart draws before the rest is added up or left to the table. Eight series colours exist. */
export const MOST_GROUPS = 8;
/** What stands for "no value". Never 0. */
export const NONE = "–";

export type TMeasureKey = "m0" | "m1";

/** One group as a chart and a table need it: numbers to draw, and the same values as text to read. */
export type TPoint = {
  key: string;
  name: string;
  m0: number | null;
  m1: number | null;
  combined: number | null;
  text: Record<TMeasureKey | "combined", string> & { empty: string };
  isOther: boolean;
};

export type TSeries = {
  /** The measures, each a series with its colour, in order. */
  series: { key: TMeasureKey; label: string; unit: TUnit; color: string }[];
  /** The two measures put together, shown as a line in the tooltip and a column in the table. */
  combined: null | { label: string; unit: TUnit };
  /** What a chart draws: at most eight groups, and "Other" after them when the rest can be added up. */
  points: TPoint[];
  /** How many groups a chart leaves out without adding them up: "and 5 more". */
  more: number;
  /** Every group, for the table. */
  rows: TPoint[];
  total: TPoint;
  /** Whether a measure leaves out items without a value, which the table then counts. */
  hasEmpty: boolean;
};

const MEASURE_KEYS: TMeasureKey[] = ["m0", "m1"];
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const CURRENCY = /^[A-Z]{3}$/;

export const textsOf = (locale: string) => (locale === "ar" ? ar : en);

/** A value as the reader reads it: digits 0 to 9, money with its currency, hours and days with their word. */
export function formatValue(value: TValue | undefined, unit: TUnit, locale: string): string {
  if (value === null || value === undefined || value === "") return NONE;
  const options: Intl.NumberFormatOptions = { numberingSystem: "latn", maximumFractionDigits: 2 };
  if (unit === "hours" || unit === "days") {
    Object.assign(options, { style: "unit", unit: unit === "hours" ? "hour" : "day", unitDisplay: "long" });
  } else if (unit && CURRENCY.test(unit)) {
    const fraction = decimalsOf(unit);
    Object.assign(options, {
      style: "currency",
      currency: unit,
      minimumFractionDigits: fraction,
      maximumFractionDigits: fraction,
    });
  }
  // `Intl` reads a decimal that is text digit by digit, so it is not rounded on the way. The types do not know it.
  return new Intl.NumberFormat(locale, options).format(value as unknown as number);
}

/** A share such as 0.62 as "62%". */
export const formatShare = (share: TValue | undefined, locale: string): string =>
  share === null || share === undefined
    ? NONE
    : new Intl.NumberFormat(locale, { numberingSystem: "latn", style: "percent", maximumFractionDigits: 0 }).format(
        Number(share)
      );

const toNumber = (value: TValue | undefined): number | null =>
  value === null || value === undefined || value === "" ? null : Number(value);

const scaled = (value: number | string, places: number): bigint => {
  const text = String(value);
  const isNegative = text.startsWith("-");
  const [whole, fraction = ""] = text.replace("-", "").split(".");
  const digits = BigInt(whole + fraction.padEnd(places, "0"));
  return isNegative ? -digits : digits;
};

const unscaled = (value: bigint, places: number): string => {
  const digits = (value < 0n ? -value : value).toString().padStart(places + 1, "0");
  const sign = value < 0n ? "-" : "";
  return places ? `${sign}${digits.slice(0, -places)}.${digits.slice(-places)}` : `${sign}${digits}`;
};

/** The exact sum of counts and decimals. Null when none of them has a value. */
export function addUp(values: TValue[]): TValue {
  const present = values.filter((value): value is number | string => value !== null && value !== "");
  if (!present.length) return null;
  if (present.every((value) => typeof value === "number" && Number.isInteger(value)))
    return present.reduce<number>((sum, value) => sum + Number(value), 0);
  const places = Math.max(...present.map((value) => (String(value).split(".")[1] ?? "").length));
  return unscaled(
    present.reduce((sum, value) => sum + scaled(value, places), 0n),
    places
  );
}

const negated = (value: number | string): TValue =>
  typeof value === "number" ? -value : value.startsWith("-") ? value.slice(1) : `-${value}`;

/** As the server does it for one group: a missing operand or a division by zero is no value, never 0. */
function combine(op: NonNullable<TCardSpec["combine"]>, a: TValue, b: TValue): TValue {
  if (a === null || b === null) return null;
  if (op === "add") return addUp([a, b]);
  if (op === "subtract") return addUp([a, negated(b)]);
  if (op === "multiply") return Number(a) * Number(b);
  return Number(b) === 0 ? null : Number(a) / Number(b);
}

/** A group's label. A bucket of dates that has no other name is shown as its first day. */
function nameOf(group: Pick<TResultGroup, "key" | "label">, locale: string): string {
  if (group.label !== group.key || !DATE.test(group.key)) return group.label;
  return new Intl.DateTimeFormat(locale, {
    numberingSystem: "latn",
    calendar: "gregory",
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${group.key}T00:00:00Z`));
}

/** Turns a result into what the charts, the table and the screen reader need, in the reader's language. */
export function toSeries(result: TCardResult, locale: string): TSeries {
  const texts = textsOf(locale);
  const units = result.measures.map(({ unit }) => unit);
  const combinedUnit = result.combined?.unit ?? null;

  const point = (group: TResultGroup, isOther = false): TPoint => {
    const [m0 = null, m1 = null] = group.values;
    return {
      key: group.key,
      name: isOther ? texts.card.other : nameOf(group, locale),
      m0: toNumber(m0),
      m1: toNumber(m1),
      combined: toNumber(group.combined),
      text: {
        m0: formatValue(m0, units[0] ?? null, locale),
        m1: units.length > 1 ? formatValue(m1, units[1] ?? null, locale) : "",
        combined: result.combined ? formatValue(group.combined, combinedUnit, locale) : "",
        empty: formatValue(group.empty_count, null, locale),
      },
      isOther,
    };
  };

  const rows = result.groups.map((group) => point(group));
  let points = rows;
  let more = 0;
  // A line follows the order of its groups, mostly time: it keeps them all.
  if (result.kind !== "line" && rows.length > MOST_GROUPS) {
    points = rows.slice(0, MOST_GROUPS);
    const rest = result.groups.slice(MOST_GROUPS);
    if (result.measures.every(({ fn }) => fn === "count" || fn === "sum")) {
      const values = result.measures.map((_, index) => addUp(rest.map((group) => group.values[index] ?? null)));
      const other: TResultGroup = {
        key: "other",
        label: texts.card.other,
        color: null,
        values,
        combined: result.combined ? combine(result.combined.op, values[0] ?? null, values[1] ?? null) : null,
        empty_count: rest.reduce((sum, group) => sum + group.empty_count, 0),
      };
      points = [...points, point(other, true)];
    } else {
      more = rest.length;
    }
  }

  return {
    series: result.measures.map(({ label, unit }, index) => ({
      key: MEASURE_KEYS[index],
      label,
      unit,
      color: `var(--chart-${index + 1})`,
    })),
    combined: result.combined && { label: texts.card.combined[result.combined.op], unit: combinedUnit },
    points,
    more,
    rows,
    total: point({ key: "total", label: texts.card.all, color: null, ...result.total }),
    hasEmpty: result.measures.some(({ fn }) => fn !== "count"),
  };
}

/** The point with the largest first value, for the sentence a screen reader hears. */
export const largest = (points: TPoint[]): TPoint | undefined =>
  points.reduce<TPoint | undefined>(
    (found, each) => ((each.m0 ?? -Infinity) > (found?.m0 ?? -Infinity) ? each : found),
    undefined
  );
