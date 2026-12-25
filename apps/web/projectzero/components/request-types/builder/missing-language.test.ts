// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TDraft, TTexts } from "../types";
import { missingLanguage } from "./missing-language";

const both = { en: "Size", ar: "المقاس" };
const none = { en: "", ar: " " };

const draft = (label: TTexts, help: TTexts, option: TTexts): TDraft => ({
  form: {
    sections: [
      {
        key: "s1",
        title: none,
        questions: [
          {
            key: "q1",
            field_id: null,
            type: "dropdown",
            label,
            help,
            required: false,
            options: [{ key: "o1", id: null, label: option }],
          },
        ],
      },
    ],
  },
  chain: { steps: [] },
});

test("nothing is missing when every text has both languages or none", () => {
  assert.deepEqual(missingLanguage(draft(both, none, both), both), []);
});

test("a text in one language is named with what it says", () => {
  assert.deepEqual(
    missingLanguage(draft({ en: "Size", ar: "" }, both, { en: "", ar: "كبير" }), { en: "Device", ar: " " }),
    [
      { path: "name", text: "Device", missing: "ar" },
      { path: "q1", text: "Size", missing: "ar" },
      { path: "o1", text: "كبير", missing: "en" },
    ]
  );
});
