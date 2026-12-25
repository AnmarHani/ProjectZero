// SPDX-License-Identifier: AGPL-3.0-only

import { decimalsOf } from "@/projectzero/fields/format";
import ar from "@/projectzero/i18n/ar/dashboards.json";
import en from "@/projectzero/i18n/en/dashboards.json";
import { BRAND, groupColor, OTHER, palette } from "./colors";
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
  /** The name where there is little room, such as "Dec 7" below a line. */
  short: string;
  /** The colour that this group has everywhere in the app, or null when it has none. */
  color: string | null;
  m0: number | null;
  m1: number | null;
  combined: number | null;
  /** The first measure at the same step of the period before. */
  before: number | null;
  text: Record<TMeasureKey | "combined" | "before", string> & { empty: string };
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
  /** Whether a measure left out items without a value, which the table then counts. */
  hasEmpty: boolean;
  /** Whether each step has a value of the period before. */
  hasBefore: boolean;
};

const MEASURE_KEYS: TMeasureKey[] = ["m0", "m1"];
/** More parts than this cannot be told apart in a circle. */
export const MOST_PARTS = 5;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const CURRENCY = /^[A-Z]{3}$/;

export const textsOf = (locale: string) => (locale === "ar" ? ar : en);

/** An empty queue has a definite count. A missing value, such as an average, stays empty. */
export function isZeroCount(result: TCardResult): boolean {
  return (
    result.kind === "number" &&
    !result.error &&
    result.total.count === 0 &&
    result.measures.length === 1 &&
    result.measures[0].fn === "count" &&
    result.total.values[0] === 0
  );
}

/**
 * A value as the reader reads it: digits 0 to 9, money with its currency, hours and days with their word. `brief` is for
 * figures in a widget, which have little room: "45.5h", and no cents where every amount is whole.
 */
export function formatValue(
  value: TValue | undefined,
  unit: TUnit,
  locale: string,
  brief?: { hasCents: boolean }
): string {
  if (value === null || value === undefined || value === "") return NONE;
  const options: Intl.NumberFormatOptions = { numberingSystem: "latn", maximumFractionDigits: 2 };
  // Less than an hour is said in minutes, and what rounds to nothing is 0 without a minus.
  const minutes = unit === "hours" ? Math.round(Number(value) * 60) : 0;
  const isShort = unit === "hours" && Math.abs(minutes) < 60;
  if (isShort) {
    Object.assign(options, { style: "unit", unit: "minute", unitDisplay: brief ? "short" : "long" });
  } else if (unit === "hours" || unit === "days") {
    Object.assign(options, {
      style: "unit",
      unit: unit === "hours" ? "hour" : "day",
      unitDisplay: brief && unit === "hours" ? "narrow" : "long",
    });
  } else if (unit && CURRENCY.test(unit)) {
    const fraction = brief?.hasCents === false ? 0 : decimalsOf(unit);
    Object.assign(options, {
      style: "currency",
      currency: unit,
      // "US$" turns into "$US" between Arabic words.
      ...(locale === "ar" && { currencyDisplay: "code" }),
      minimumFractionDigits: fraction,
      maximumFractionDigits: fraction,
    });
  }
  // `Intl` reads a decimal that is text digit by digit, so it is not rounded on the way. The types do not know it.
  return new Intl.NumberFormat(locale, options).format(isShort ? minutes || 0 : (value as unknown as number));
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

type TGrouping = NonNullable<TCardSpec["group_by"]>;

/** The name of a group, whole and short. A bucket of dates is named as people say it: a month, or its days. */
function nameOf(
  { key, label }: Pick<TResultGroup, "key" | "label">,
  bucket: TGrouping["bucket"] | undefined,
  locale: string
): [string, string] {
  if (label !== key || !DATE.test(key)) return [label, label];
  const first = new Date(`${key}T00:00:00Z`);
  const format = (options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(locale, { numberingSystem: "latn", calendar: "gregory", timeZone: "UTC", ...options });
  const day = format({ day: "numeric", month: "short" });
  if (bucket === "year") return [key.slice(0, 4), key.slice(0, 4)];
  if (bucket === "month")
    return [format({ month: "long", year: "numeric" }).format(first), format({ month: "short" }).format(first)];
  if (bucket === "week" || bucket === "quarter") {
    const last = new Date(first);
    if (bucket === "week") last.setUTCDate(last.getUTCDate() + 6);
    else last.setUTCMonth(last.getUTCMonth() + 3, 0);
    const range = format({ day: "numeric", month: "short", year: "numeric" }).formatRange(first, last);
    return [range, bucket === "week" ? day.format(first) : format({ month: "short", year: "2-digit" }).format(first)];
  }
  return [format({ day: "numeric", month: "short", year: "numeric" }).format(first), day.format(first)];
}

/** Turns a result into what the charts, the table and the screen reader need, in the reader's language. */
export function toSeries(result: TCardResult, locale: string, groupedBy?: TCardSpec["group_by"]): TSeries {
  const texts = textsOf(locale);
  const units = result.measures.map(({ unit }) => unit);
  const combinedUnit = result.combined?.unit ?? null;
  const all = result.groups.flatMap(({ values, combined, previous }) => values.concat(combined, previous ?? []));
  const brief = { hasCents: all.concat(result.total.values).some((value) => Number(value ?? 0) % 1 !== 0) };
  const say = (value: TValue | undefined, unit: TUnit) => formatValue(value, unit, locale, brief);

  const point = (group: TResultGroup, isOther = false): TPoint => {
    const [m0 = null, m1 = null] = group.values;
    const [name, short] = isOther ? [texts.card.other, texts.card.other] : nameOf(group, groupedBy?.bucket, locale);
    const before = group.previous?.[0] ?? null;
    return {
      key: group.key,
      name,
      short,
      color: isOther ? OTHER : groupColor(groupedBy?.key, group.key, group.color),
      before: toNumber(before),
      m0: toNumber(m0),
      m1: toNumber(m1),
      combined: toNumber(group.combined),
      text: {
        m0: say(m0, units[0] ?? null),
        m1: units.length > 1 ? say(m1, units[1] ?? null) : "",
        combined: result.combined ? say(group.combined, combinedUnit) : "",
        before: say(before, units[0] ?? null),
        empty: say(group.empty_count, null),
      },
      isOther,
    };
  };

  const rows = result.groups.map((group) => point(group));
  let points = rows;
  let more = 0;
  // Steps of time keep their order, and none of them can be left out.
  if (result.kind !== "line" && !groupedBy?.bucket && rows.length > MOST_GROUPS) {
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
      // One measure wears the colour of the brand. Two need two that are easy to tell apart.
      color: result.measures.length > 1 ? palette(index) : BRAND,
    })),
    combined: result.combined && { label: texts.card.combined[result.combined.op], unit: combinedUnit },
    points,
    more,
    rows,
    total: point({ key: "total", label: texts.card.all, color: null, ...result.total }),
    hasEmpty: result.total.empty_count > 0 && result.measures.some(({ fn }) => fn !== "count"),
    hasBefore: result.groups.some(({ previous }) => !!previous),
  };
}

/** The point with the largest first value, for the sentence a screen reader hears. */
export const largest = (points: TPoint[]): TPoint | undefined =>
  points.reduce<TPoint | undefined>(
    (found, each) => ((each.m0 ?? -Infinity) > (found?.m0 ?? -Infinity) ? each : found),
    undefined
  );
