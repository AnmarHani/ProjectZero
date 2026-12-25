// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { addUp, formatShare, formatValue, isZeroCount, largest, NONE, toSeries } from "./series";
import type { TCardResult, TResultGroup, TValue } from "./types";

const group = (label: string, values: TValue[], extra: Partial<TResultGroup> = {}): TResultGroup => ({
  key: label.toLowerCase(),
  label,
  color: null,
  values,
  combined: null,
  empty_count: 0,
  ...extra,
});

const result = (extra: Partial<TCardResult> = {}): TCardResult => ({
  computed_at: "2026-12-18T10:00:00Z",
  kind: "bar",
  measures: [{ label: "Count", fn: "count", unit: null }],
  combined: null,
  groups: [],
  total: { values: [0], combined: null, empty_count: 0, count: 0 },
  truncated: false,
  scope_notice: true,
  ignored: [],
  error: null,
  ...extra,
});

/** Intl puts a no-break space between an amount and its currency in some languages. */
const plain = (text: string) => text.replace(/\s/g, " ");

test("only a single count with a real zero can stand for an empty queue", () => {
  const queue = result({ kind: "number" });
  assert.equal(isZeroCount(queue), true);
  assert.equal(toSeries(queue, "ar").total.text.m0, "0");
  assert.equal(isZeroCount(result()), false);
  assert.equal(isZeroCount({ ...queue, total: { ...queue.total, count: 2, values: [2] } }), false);
  assert.equal(isZeroCount({ ...queue, total: { ...queue.total, values: [null] } }), false);
  assert.equal(isZeroCount({ ...queue, measures: [{ label: "Average", fn: "avg", unit: "hours" }] }), false);
  assert.equal(isZeroCount({ ...queue, measures: [...queue.measures, ...queue.measures] }), false);
  assert.equal(isZeroCount({ ...queue, error: { code: "forbidden", message: "Unavailable" } }), false);
});

test("one measure gives one series in the first colour, and the figures as text", () => {
  const series = toSeries(
    result({
      groups: [group("IT", [48]), group("HR", [12])],
      total: { values: [60], combined: null, empty_count: 0, count: 60 },
    }),
    "en"
  );
  assert.deepEqual(
    series.series.map(({ key, color }) => [key, color]),
    [["m0", "var(--bg-accent-primary)"]]
  );
  assert.deepEqual(
    series.points.map(({ name, m0, text }) => [name, m0, text.m0]),
    [
      ["IT", 48, "48"],
      ["HR", 12, "12"],
    ]
  );
  assert.equal(series.combined, null);
  assert.equal(series.total.text.m0, "60");
  assert.equal(series.hasEmpty, false);
});

test("two measures keep their colours in order, and their combined value is read as text", () => {
  const series = toSeries(
    result({
      measures: [
        { label: "Sum of Estimated price", fn: "sum", unit: "USD" },
        { label: "Sum of Budget", fn: "sum", unit: "USD" },
      ],
      combined: { op: "divide", unit: null },
      groups: [group("IT", ["48200.00", "50000.00"], { combined: "0.964" })],
    }),
    "en"
  );
  assert.deepEqual(
    series.series.map(({ key, color }) => [key, color]),
    [
      ["m0", "var(--chart-1)"],
      ["m1", "var(--chart-2)"],
    ]
  );
  const [it] = series.points;
  assert.deepEqual([it.m0, it.m1, it.combined], [48200, 50000, 0.964]);
  assert.deepEqual([it.text.m0, it.text.m1, it.text.combined], ["$48,200.00", "$50,000.00", "0.96"]);
  assert.deepEqual(series.combined, { label: "Ratio", unit: null });
});

test("a sum of more than eight groups adds the rest into Other, exactly", () => {
  const groups = Array.from({ length: 11 }, (_, index) => group(`G${index + 1}`, [`${20 - index}.10`]));
  const series = toSeries(result({ measures: [{ label: "Sum", fn: "sum", unit: "KWD" }], groups }), "en");
  assert.equal(series.points.length, 9);
  const other = series.points[8];
  assert.equal(other.isOther, true);
  assert.equal(other.name, "Other");
  // 12.10 + 11.10 + 10.10, without a float on the way.
  assert.equal(other.m0, 33.3);
  assert.equal(plain(other.text.m0), "KWD 33.300");
  assert.equal(series.more, 0);
  assert.equal(series.rows.length, 11);
});

test("a widget says hours briefly, and cents only where an amount has some", () => {
  const texts = (unit: string, values: string[]) =>
    toSeries(
      result({ measures: [{ label: "Sum", fn: "sum", unit }], groups: values.map((value) => group("G", [value])) }),
      "en"
    ).points.map(({ text }) => text.m0);
  assert.deepEqual(texts("hours", ["6.25"]), ["6.25h"]);
  assert.deepEqual(texts("USD", ["48200.00", "50000"]), ["$48,200", "$50,000"]);
  assert.deepEqual(texts("USD", ["48200.00", "0.50"]), ["$48,200.00", "$0.50"]);
});

test("steps of time are all there, however many", () => {
  const groups = Array.from({ length: 13 }, (_, index) => group(`2026-0${(index % 9) + 1}-01`, [index]));
  const series = toSeries(result({ groups }), "en", { key: "target_date", bucket: "week" });
  assert.equal(series.points.length, 13);
  assert.equal(series.points.at(-1)?.isOther, false);
});

test("an average of more than eight groups shows eight and says how many more, never adding them up", () => {
  const groups = Array.from({ length: 13 }, (_, index) => group(`G${index + 1}`, [`${index}.5`]));
  const total = { values: ["6.5"], combined: null, empty_count: 2, count: 15 };
  const series = toSeries(result({ measures: [{ label: "Average", fn: "avg", unit: "hours" }], groups, total }), "en");
  assert.equal(series.points.length, 8);
  assert.equal(
    series.points.some(({ isOther }) => isOther),
    false
  );
  assert.equal(series.more, 5);
  assert.equal(series.rows.length, 13);
  assert.equal(series.hasEmpty, true);
});

test("a line keeps all its points", () => {
  const groups = Array.from({ length: 13 }, (_, index) => group(`W${index + 1}`, [index]));
  const series = toSeries(result({ kind: "line", groups }), "en");
  assert.equal(series.points.length, 13);
  assert.equal(series.more, 0);
});

test("no value is a dash and no number, never 0", () => {
  const series = toSeries(
    result({
      measures: [
        { label: "Average", fn: "avg", unit: null },
        { label: "Sum", fn: "sum", unit: null },
      ],
      combined: { op: "subtract", unit: null },
      groups: [group("IT", [null, "4.5"], { combined: null, empty_count: 3 })],
    }),
    "en"
  );
  const [it] = series.points;
  assert.equal(it.m0, null);
  assert.equal(it.text.m0, NONE);
  assert.equal(it.text.combined, NONE);
  assert.equal(it.text.empty, "3");
  assert.equal(formatValue(null, "USD", "en"), NONE);
  assert.equal(formatShare(null, "en"), NONE);
});

test("money in USD has cents and in KWD has three decimals", () => {
  assert.equal(formatValue("48200", "USD", "en"), "$48,200.00");
  assert.equal(plain(formatValue("0.105", "KWD", "en")), "KWD 0.105");
  assert.equal(formatValue("1234.567", null, "en"), "1,234.57");
  assert.equal(formatValue("6.25", "hours", "en"), "6.25 hours");
  assert.equal(formatValue("0.15", "hours", "en"), "9 minutes");
  assert.equal(formatValue("0.02", "hours", "en", { hasCents: false }), "1 min");
  assert.equal(formatValue("-0.001", "hours", "en"), "0 minutes");
  assert.equal(formatValue(1, "days", "en"), "1 day");
  assert.equal(addUp(["0.10", "0.10", "0.105"]), "0.305");
  assert.equal(addUp([3, null, 4]), 7);
  assert.equal(addUp([null, null]), null);
  assert.equal(addUp(["-1.5", "0.25"]), "-1.25");
});

test("in Arabic the digits stay 0 to 9 and the words are Arabic", () => {
  const amount = formatValue("48200", "USD", "ar");
  assert.match(amount, /48,200\.00\sUSD/);
  assert.doesNotMatch(amount, /[٠-٩]/);
  assert.match(formatValue("6", "hours", "ar"), /^6 ساعات$/);
  assert.equal(formatShare("0.62", "ar").replace(/[\u200e\u200f]/g, ""), "62%");
  const groups = Array.from({ length: 9 }, (_, index) => group(`G${index + 1}`, [9 - index]));
  assert.equal(toSeries(result({ groups }), "ar").points[8].name, "أخرى");
});

test("a bucket of dates without a name of its own is shown as its first day", () => {
  const series = toSeries(result({ kind: "line", groups: [group("2027-01-04", [3], { key: "2027-01-04" })] }), "en");
  assert.equal(series.points[0].name, "Jan 4, 2027");
});

test("a result with an error has no points", () => {
  const series = toSeries(
    result({
      error: { code: "field_unavailable", message: "A field this card uses is not available. Choose another field." },
    }),
    "en"
  );
  assert.deepEqual(series.points, []);
  assert.equal(series.total.text.m0, "0");
});

test("the largest group is found by its first value", () => {
  const series = toSeries(result({ groups: [group("HR", [12]), group("IT", [48]), group("Ops", [null])] }), "en");
  assert.equal(largest(series.points)?.name, "IT");
  assert.equal(largest([]), undefined);
});
