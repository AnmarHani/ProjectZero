// SPDX-License-Identifier: AGPL-3.0-only

// From apps/web: ../../packages/i18n/node_modules/.bin/tsx --test projectzero/fields/format.test.ts

import assert from "node:assert/strict";
import { test } from "node:test";
import { displayValue, offeredOptions } from "./format";
import { momentAt, timeFrom, wallClock } from "./time";
import type { TField, TFieldType, TFieldValue } from "./types";

const name = (en: string, ar: string) => ({ en, ar, label: en });
const OPTIONS: TField["options"] = [
  { id: "low", label: name("Low", "منخفض"), color: "#0a0", archived: false },
  { id: "high", label: name("High", "مرتفع"), color: "#a00", archived: false },
  { id: "old", label: name("Old", ""), color: "#aaa", archived: true },
];
const TYPES: TFieldType[] = [
  ...(["text", "long_text", "number", "date", "dropdown", "checkbox", "money", "datetime", "labels"] as const),
  ...(["person", "rating", "progress", "link", "file", "relation"] as const),
  ...(["people", "department", "email", "phone", "files"] as const),
];

const show = (type: TFieldType, value: TFieldValue, { locale = "en", zone = "UTC", currency = "USD" } = {}) =>
  // Intl puts marks of direction and unbreakable spaces around amounts.
  displayValue({ type, options: OPTIONS, config: { currency } }, value, locale, zone)
    .replace(/[‎‏؜]/g, "")
    .replace(/ /g, " ");

test("an amount has the decimals of its currency", () => {
  assert.equal(show("money", "1200.5"), "$1,200.50");
  assert.equal(show("money", "1200", { currency: "JPY" }), "¥1,200");
  assert.equal(show("money", "1200.125", { currency: "KWD" }), "KWD 1,200.125");
  assert.equal(show("money", "0.1", { currency: "IQD" }), "IQD 0.100");
  assert.equal(show("money", "99999999999999.99"), "$99,999,999,999,999.99");
});

test("a date with a time is shown where the person is", () => {
  const evening = "2027-01-31T23:30:00Z";
  assert.match(show("datetime", evening), /^Jan 31, 2027, 11:30\sPM$/);
  assert.match(show("datetime", evening, { zone: "Asia/Riyadh" }), /^Feb 01, 2027, 2:30\sAM$/);
  assert.equal(show("date", "2027-01-31", { zone: "America/New_York" }), "Jan 31, 2027");
});

test("Arabic keeps the digits 0 to 9", () => {
  const arabic = { locale: "ar", zone: "Asia/Riyadh" };
  assert.match(show("money", "1200.50", arabic), /1,200\.50\sUSD$/);
  assert.equal(show("number", "1234.5", arabic), "1,234.5");
  assert.match(show("progress", 80, arabic), /^80/);
  assert.equal(show("rating", 3, arabic), "3 من 5");
  assert.equal(show("date", "2027-01-05", arabic), "5 يناير 2027");
  assert.match(show("datetime", "2027-01-31T23:30:00Z", arabic), /^1 فبراير 2027.* 2:30/);
});

test("choices, boxes, people, files and work items are words", () => {
  assert.equal(show("dropdown", "high", { locale: "ar" }), "مرتفع");
  assert.equal(show("labels", ["high", "low"]), "Low, High");
  assert.equal(show("dropdown", "old", { locale: "ar" }), "Old");
  assert.equal(show("checkbox", true), "Yes");
  assert.equal(show("checkbox", false), "No");
  assert.equal(show("rating", 3), "3 of 5");
  assert.equal(show("progress", 0), "0%");
  assert.equal(show("file", { id: "f", name: "quote.pdf", size: 1 }), "quote.pdf");
  assert.equal(show("department", { id: "d", name: "Finance" }), "Finance");
  const files = ["quote.pdf", "photo.jpg"].map((file, at) => ({ id: `${at}`, name: file, size: 1 }));
  assert.equal(show("files", files), "quote.pdf, photo.jpg");
  assert.equal(show("files", files, { locale: "ar" }), "quote.pdf، photo.jpg");
  assert.equal(show("relation", { id: "i", ref: "WEB-12", name: "Menu", project_id: "p" }), "WEB-12 Menu");
  const person = { type: "person" as const, options: [], config: {} };
  assert.equal(
    displayValue(person, "u", "en", "UTC", () => "Sara"),
    "Sara"
  );
  assert.equal(displayValue(person, "u", "en", "UTC"), "");
  const people = { ...person, type: "people" as const };
  const names: Record<string, string> = { u: "Sara", v: "Omar" };
  assert.equal(
    displayValue(people, ["u", "gone", "v"], "en", "UTC", (id) => names[id]),
    "Sara, Omar"
  );
});

test("a work item that the reader cannot open has no name", () => {
  assert.equal(show("relation", { private: true }), "Private item");
  assert.equal(show("relation", { private: true }, { locale: "ar" }), "عنصر خاص");
});

test("an empty value is no text, whatever the type", () => {
  for (const type of TYPES) for (const empty of [null, "", []]) assert.equal(show(type, empty), "", type);
});

test("an archived option is offered only where it is the value", () => {
  assert.deepEqual(
    offeredOptions(OPTIONS, null).map(({ id }) => id),
    ["low", "high"]
  );
  assert.equal(offeredOptions(OPTIONS, "old").length, 3);
});

test("a time of day becomes a moment with the offset of its time zone and back", () => {
  assert.equal(momentAt("2027-01-31", "09:30", "Asia/Riyadh"), "2027-01-31T09:30:00+03:00");
  assert.equal(momentAt("2027-01-31", "09:30", "UTC"), "2027-01-31T09:30:00+00:00");
  // The clock of Berlin goes forward at two in the morning of 28 March 2027.
  assert.equal(momentAt("2027-03-28", "01:30", "Europe/Berlin"), "2027-03-28T01:30:00+01:00");
  assert.equal(momentAt("2027-03-28", "03:30", "Europe/Berlin"), "2027-03-28T03:30:00+02:00");
  assert.deepEqual(wallClock(new Date("2027-01-31T23:30:00Z"), "Asia/Riyadh"), ["2027-02-01", "02:30"]);
  assert.deepEqual(wallClock(new Date("2027-01-31T00:00:00Z"), "UTC"), ["2027-01-31", "00:00"]);
});

test("a time can be typed as people write it", () => {
  const times = { "9": "09:00", "9:17": "09:17", "917": "09:17", "1417": "14:17", "9:17 pm": "21:17", "12am": "00:00" };
  for (const [typed, time] of Object.entries({ ...times, "2:30 م": "14:30", "2:30 ص": "02:30" }))
    assert.equal(timeFrom(typed), time, typed);
  for (const typed of ["", "25", "9:75", "13 pm", "noon"]) assert.equal(timeFrom(typed), null, typed);
});

test("formulas use their result type and failures never become zero", () => {
  const formula = (result_type: string, value: TFieldValue) =>
    displayValue({ type: "formula", config: { result_type }, options: [] }, value, "en", "UTC");
  assert.equal(formula("money:USD", "1150"), "$1,150.00");
  assert.equal(formula("number", 0), "0");
  assert.equal(formula("checkbox", false), "No");
  assert.equal(formula("text", "Yes"), "Yes");
  assert.equal(formula("number", { error: "divide_by_zero", message: "No result" }), "–");
});
