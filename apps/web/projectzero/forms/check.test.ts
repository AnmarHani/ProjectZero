// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { toSend, wrongIn, wrongWith } from "./check";
import type { TItem, TValue } from "./types";

const OPTIONS = ["blue1", "gold1", "green"].map((id) => ({ id, label: id }));
const item = (type: TItem["type"], more: Partial<TItem> = {}): TItem => ({
  id: "one1",
  type,
  title: "",
  help: "",
  show_if: null,
  options: OPTIONS,
  ...more,
});

test("an answer is checked as the server checks it", () => {
  const cases: [TItem, TValue | undefined, string | null][] = [
    [item("short_text"), undefined, null],
    [item("short_text", { required: true }), "  ", "required"],
    [item("yes_no", { required: true }), false, null],
    [item("number", { required: true }), 0, null],
    [item("short_text", { longest: 3 }), "four", "too_long"],
    [item("short_text", { shortest: 3 }), "ab", "too_short"],
    [item("short_text", { pattern: "digits" }), "12a", "digits"],
    [item("short_text", { pattern: "digits" }), "٣٤", null],
    [item("short_text", { pattern: "letters" }), "Müller عمر", null],
    [item("choice"), { other: " " }, "other"],
    [item("choices", { low: 2 }), ["blue1"], "too_few"],
    [item("choices", { high: 1 }), ["blue1", "gold1"], "too_many"],
    [item("number", { whole: true }), 2.5, "whole"],
    [item("number", { low: 3 }), 2, "too_small"],
    [item("number", { high: 3 }), 4, "too_large"],
    [item("date", { low: "2027-01-01" }), "2026-12-31", "too_early"],
    [item("ranking"), ["blue1"], "order"],
    [item("ranking"), ["blue1", "green", "gold1"], null],
    [item("table", { required: true, rows: OPTIONS }), { blue1: "x" }, "rows"],
    [item("email"), "sara@", "email"],
    [item("email"), "sara@example.com", null],
    [item("phone"), "+49 30 / 1234-56", null],
    [item("phone"), "call me", "phone"],
    [item("link"), "javascript:alert(1)", "link"],
    [item("link"), "https://example.com/a", null],
  ];
  for (const [question, value, code] of cases)
    assert.equal(wrongWith(question, value), code, `${question.type} ${JSON.stringify(value)}`);
});

test("hidden questions are neither checked nor sent", () => {
  const items = [
    item("yes_no"),
    item("short_text", {
      id: "two2",
      required: true,
      show_if: { match: "all", conditions: [{ question: "one1", op: "is", value: true }] },
    }),
  ];
  assert.deepEqual(wrongIn(items, { one1: true }), { two2: "required" });
  assert.deepEqual(wrongIn(items, { one1: false }), {});
  assert.deepEqual(toSend(items, { one1: false, two2: "x" }), { one1: false });
});
