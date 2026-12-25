// SPDX-License-Identifier: AGPL-3.0-only

import { sumBy } from "lodash-es";
import { BRAND } from "@/projectzero/dashboards/colors";
import type { TPoint, TSeries } from "@/projectzero/dashboards/series";
import type { TBar, TQuestionSummary } from "../types";

type TWords = { yes: string; no: string; other: string; answers: string };

const number = (locale: string, options?: Intl.NumberFormatOptions) =>
  new Intl.NumberFormat(locale, { numberingSystem: "latn", ...options });

/** How a day, a month, a year or an hour is called below its column. */
function momentOf(key: string, unit: TQuestionSummary["unit"], locale: string): string {
  if (unit === "hour") return `${key}:00`;
  if (unit === "year") return key;
  const day = new Date(`${unit === "month" ? `${key}-01` : key}T12:00:00Z`);
  return day.toLocaleDateString(locale, {
    timeZone: "UTC",
    numberingSystem: "latn",
    month: "short",
    ...(unit === "month" ? { year: "numeric" } : { day: "numeric" }),
  });
}

export function nameOf(bar: TBar, unit: TQuestionSummary["unit"], words: TWords, locale: string): string {
  if (bar.label !== undefined) return bar.label;
  if (bar.from !== undefined && bar.to !== undefined)
    return `${number(locale).format(bar.from)} \u2013 ${number(locale).format(bar.to)}`;
  if (typeof bar.key === "boolean") return bar.key ? words.yes : words.no;
  if (bar.key === "other") return words.other;
  return unit ? momentOf(String(bar.key), unit, locale) : String(bar.key);
}

/** Counted answers in the shape that the charts of the dashboards draw. */
export function seriesOf(
  { bars = [], unit, answers }: Pick<TQuestionSummary, "bars" | "unit" | "answers">,
  words: TWords,
  locale: string,
  hasShare = false
): TSeries {
  const share = number(locale, { style: "percent", maximumFractionDigits: 0 });
  const point = (key: string, name: string, count: number, isOther = false): TPoint => {
    const text = number(locale).format(count);
    return {
      key,
      name,
      short: name,
      color: null,
      m0: count,
      m1: null,
      combined: null,
      before: null,
      text: {
        m0: hasShare && answers ? `${text} (${share.format(count / answers)})` : text,
        m1: "",
        combined: "",
        before: "",
        empty: "",
      },
      isOther,
    };
  };
  const points = bars.map((bar) =>
    point(String(bar.key), nameOf(bar, unit, words, locale), bar.count, bar.key === "other")
  );
  return {
    series: [{ key: "m0", label: words.answers, unit: null, color: BRAND }],
    combined: null,
    points,
    more: 0,
    rows: points,
    total: point("", "", sumBy(bars, "count")),
    hasEmpty: false,
    hasBefore: false,
  };
}
