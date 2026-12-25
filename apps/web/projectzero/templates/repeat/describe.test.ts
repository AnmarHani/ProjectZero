// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import { repeatWords } from "../../components/personal-tasks/schedule";
import personalAr from "../../i18n/ar/personal.json";
import templatesAr from "../../i18n/ar/templates.json";
import personalEn from "../../i18n/en/personal.json";
import templatesEn from "../../i18n/en/templates.json";
import { describe } from "./describe";

const ICU = createRequire(import.meta.resolve("@plane/i18n"))("i18next-icu").default;
const formatter = new ICU({
  parseLngForICU: (language: string) => (language === "ar" ? "ar-u-nu-latn-ca-gregory" : language),
});
formatter.init();

function sentence(locale: "en" | "ar", repeat: Parameters<typeof describe>[0]["repeat"], after = 0) {
  const personal = locale === "ar" ? personalAr : personalEn;
  const templates = locale === "ar" ? templatesAr : templatesEn;
  function t(key: string, params: Record<string, unknown> = {}): string {
    const [namespace, path] = key.split(":");
    const source = namespace === "pz-templates" ? templates : personal;
    const text = path.split(".").reduce<unknown>((obj, k) => (obj as Record<string, unknown>)[k], source);
    assert.equal(typeof text, "string");
    return formatter.parse(text, params, locale, namespace, key);
  }
  return describe(
    { repeat, after_done_days: after, state: "on", next_start_on: null },
    locale,
    (rule) => repeatWords(rule, locale, 0, t),
    t
  );
}

test("repeat summaries order weekdays from the viewer's first day, and explain short months", () => {
  assert.equal(sentence("en", { unit: "day", every: 1 }), "Every day");
  assert.equal(sentence("en", { unit: "week", every: 2, days: [2, 6] }), "Every 2 weeks on Sunday and Wednesday");
  assert.equal(sentence("en", { unit: "month", every: 1, day: 25 }), "Every month on day 25");
  assert.equal(
    sentence("en", { unit: "month", every: 1, day: 31 }),
    "Every month on day 31, or the last day of shorter months"
  );
  assert.equal(sentence("en", { unit: "year", every: 1, day: 25 }), "Every year");
  assert.equal(sentence("en", null, 5), "5 days after the last one is finished");
});

test("Arabic repeat wording distinguishes one, two, a few and many", () => {
  for (const [n, text] of [
    [1, "كل يوم"],
    [2, "كل يومين"],
    [3, "كل 3 أيام"],
    [11, "كل 11 يومًا"],
  ] as const)
    assert.equal(sentence("ar", { unit: "day", every: n }), text);
  assert.match(sentence("ar", { unit: "week", every: 2, days: [2, 6] }), /كل أسبوعين.*الأحد.*الأربعاء/);
  assert.equal(sentence("ar", null, 2), "بعد يومين من انتهاء السابق");
  assert.match(sentence("ar", { unit: "month", every: 1, day: 31 }), /آخر يوم/);
});
