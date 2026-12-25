// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { LONGEST_TEXT, serializeSpec } from "./editor/spec";
import { formatValue, NONE } from "./series";
import { dataWidgets, insertVariable, textParts, widgetTotal } from "./text-variables";
import type { TCard, TCardResult } from "./types";

const card: TCard = {
  id: "eaa47207-f541-4c49-bad1-648e09f3ad3e",
  kind: "number",
  title: "Requests",
  spec: { source: "requests", measures: [{ fn: "count" }] },
  layout: { x: 0, y: 0, w: 4, h: 3 },
  version: 3,
};
const token = `{{widget:${card.id}}}`;
const context = {
  dashboard: {
    id: "dashboard",
    cards: [card],
    filters: { status: "open" },
    name: { en: "Team", ar: "الفريق", label: "Team" },
  },
  cardId: "note",
  visitFilters: { department: "IT" },
  viewer: "Huda",
  today: new Date("2026-12-20T22:30:00Z"),
  timeZone: "Asia/Riyadh",
  locale: "en",
};

const result: TCardResult = {
  computed_at: "2026-12-20T22:30:00Z",
  kind: "number",
  measures: [{ label: "Count", fn: "count", unit: null }],
  combined: null,
  groups: [],
  total: { values: [0], combined: null, empty_count: 0, count: 0 },
  truncated: false,
  scope_notice: true,
  ignored: [],
  error: null,
};

test("inserting at the caret replaces the selection and never truncates a token", () => {
  assert.deepEqual(insertVariable("Hi team.", "viewer", 3, 7), { text: "Hi {{viewer}}.", caret: 13 });
  const full = "x".repeat(LONGEST_TEXT);
  assert.equal(insertVariable(full, "today", 0, 0), null);
  assert.equal(insertVariable(full, "today", 0, 9)?.text.length, LONGEST_TEXT);
});

test("names and the local day follow the person reading the text", () => {
  const text = "{{viewer}}\n{{dashboard}} · {{today}}";
  assert.deepEqual(textParts(text, context), [
    { value: "Huda" },
    "\n",
    { value: "Team" },
    " · ",
    { value: "Dec 21, 2026" },
  ]);
  assert.deepEqual(textParts(text, { ...context, viewer: "هدى", locale: "ar" }), [
    { value: "هدى" },
    "\n",
    { value: "الفريق" },
    " · ",
    { value: "21 ديسمبر 2026" },
  ]);
  assert.deepEqual(textParts("{{viewer}}", { ...context, viewer: undefined }), [{ value: NONE }]);
});

test("unknown and malformed expressions stay literal and names cannot introduce expressions", () => {
  const literal = "<script>... </script> {{unknown}} {{widget:other}} {{{viewer}}} {{2+2}}";
  assert.deepEqual(textParts(literal, context), [literal]);
  assert.deepEqual(textParts("{{viewer}}{{viewer}}", { ...context, viewer: token }), [
    { value: token },
    { value: token },
  ]);
  const text = `{{dashboard}} ${token}`;
  assert.deepEqual(serializeSpec("text", { text }), { text });
});

test("references use this dashboard's saved filters and the current visit filters separately", () => {
  const reference = {
    card,
    dashboardId: "dashboard",
    savedFilters: context.dashboard.filters,
    visitFilters: context.visitFilters,
  };
  assert.deepEqual(textParts(token + token, context), [reference, reference]);
  const visitFilters = { department: "Finance" };
  assert.deepEqual(textParts(token, { ...context, visitFilters }), [{ ...reference, visitFilters }]);
  const dashboard = { ...context.dashboard, filters: {} };
  assert.deepEqual(textParts(token, { ...context, dashboard }), [{ ...reference, savedFilters: {} }]);
});

test("missing, text, section and self references never trigger a data request", () => {
  for (const cards of [[], [{ ...card, kind: "text" }], [{ ...card, kind: "group" }]] as TCard[][]) {
    assert.deepEqual(dataWidgets(cards, context.cardId), []);
    assert.deepEqual(textParts(token, { ...context, dashboard: { ...context.dashboard, cards } }), [NONE]);
  }
  assert.deepEqual(textParts(token, { ...context, cardId: card.id }), [NONE]);
});

test("zero, no result and an error with cached totals are distinct", () => {
  assert.equal(widgetTotal(result, "en"), "0");
  assert.equal(widgetTotal(undefined, "en"), NONE);
  assert.equal(widgetTotal({ ...result, error: { code: "gone", message: "Unavailable" } }, "en"), NONE);
  assert.equal(widgetTotal({ ...result, total: { ...result.total, values: [null] } }, "en"), NONE);
});

test("prefer the combined value, including an undefined ratio, and respect the widget's units", () => {
  const pair: TCardResult = {
    ...result,
    measures: [
      { fn: "sum", unit: "SAR", label: "Cost" },
      { fn: "count", unit: null, label: "Count" },
    ],
    total: { values: ["20.50", 2], combined: "10.25", count: 2, empty_count: 0 },
  };
  const combined: TCardResult = { ...pair, combined: { op: "divide", unit: "SAR" } };
  for (const locale of ["en", "ar"]) {
    assert.equal(widgetTotal(pair, locale), formatValue("20.50", "SAR", locale));
    assert.equal(widgetTotal(combined, locale), formatValue("10.25", "SAR", locale));
    assert.equal(widgetTotal({ ...combined, total: { ...pair.total, combined: null } }, locale), NONE);
  }
});

test("doc links use explicit IDs in templates and names cannot create new links", () => {
  const projectId = "11111111-1111-4111-8111-111111111111";
  const pageId = "22222222-2222-4222-8222-222222222222";
  const link = `{{doc:${projectId}:${pageId}}}`;
  assert.deepEqual(textParts(link, context), [{ projectId, pageId }]);
  assert.deepEqual(textParts("{{viewer}}", { ...context, viewer: link }), [{ value: link }]);
  assert.deepEqual(textParts("{{doc:other}}", context), ["{{doc:other}}"]);
});
