// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { nameOf, seriesOf } from "./series";

const WORDS = { yes: "Yes", no: "No", other: "Other", answers: "Answers" };

test("a column is called what people chose", () => {
  assert.equal(nameOf({ key: true, count: 1 }, undefined, WORDS, "en"), "Yes");
  assert.equal(nameOf({ key: "blue1", label: "Blue", count: 1 }, undefined, WORDS, "en"), "Blue");
  assert.equal(nameOf({ key: "other", count: 1 }, undefined, WORDS, "en"), "Other");
  assert.equal(nameOf({ key: 0, from: 0.5, to: 10, count: 1 }, undefined, WORDS, "en"), "0.5 \u2013 10");
  assert.equal(nameOf({ key: "2026-12-07", count: 1 }, "day", WORDS, "en"), "Dec 7");
  assert.equal(nameOf({ key: "2026-12", count: 1 }, "month", WORDS, "en"), "Dec 2026");
  assert.equal(nameOf({ key: "09", count: 1 }, "hour", WORDS, "en"), "09:00");
});

test("shares are of the people who answered, not of the ticks", () => {
  const bars = [
    { key: "a111", label: "A", count: 3 },
    { key: "b111", label: "B", count: 4 },
  ];
  const { points, total } = seriesOf({ bars, answers: 4 }, WORDS, "en", true);
  assert.deepEqual(
    points.map(({ text }) => text.m0),
    ["3 (75%)", "4 (100%)"]
  );
  assert.equal(total.m0, 7);
});
