// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { linesOf } from "@/orgdesk/ai/fill";
import type { TRequestType } from "../types";
import { typeFillPairs, withTypeFilled } from "./fill-texts";

const type = {
  name: { en: "New laptop", ar: "", label: "New laptop" },
  draft: {
    form: {
      sections: [
        {
          key: "s1",
          title: { en: "", ar: "الجهاز" },
          questions: [
            {
              key: "q1",
              field_id: null,
              type: "dropdown",
              label: { en: "Size", ar: "" },
              help: { en: "", ar: "" },
              required: false,
              options: [{ key: "o1", id: null, label: { en: "Large", ar: "كبير" } }],
            },
          ],
        },
      ],
    },
    chain: { steps: [{ key: "st1", name: { en: "", ar: "المدير" }, rule: "any", approvers: [] }] },
  },
} as unknown as TRequestType;

test("the builder sends every text that has one language only, from every tab", () => {
  const pairs = typeFillPairs(type);
  assert.deepEqual(
    pairs.map(({ key, about }) => [key, about]),
    [
      ["name", "request_type"],
      ["s1", "section"],
      ["q1:label", "question"],
      ["q1:help", "help"],
      ["o1", "option"],
      ["st1", "step"],
    ]
  );
  assert.deepEqual(
    linesOf(pairs).map(({ text, to }) => [text, to]),
    [
      ["New laptop", "ar"],
      ["الجهاز", "en"],
      ["Size", "ar"],
      ["المدير", "en"],
    ]
  );
});

test("a filled text goes into its own place and nowhere else", () => {
  assert.deepEqual(withTypeFilled(type, "name", "ar", "حاسوب جديد"), { name: { en: "New laptop", ar: "حاسوب جديد" } });

  const { draft } = withTypeFilled(type, "q1:label", "ar", "المقاس");
  const question = draft!.form.sections[0].questions[0];
  assert.deepEqual(question.label, { en: "Size", ar: "المقاس" });
  assert.deepEqual(question.help, { en: "", ar: "" });
  assert.deepEqual(draft!.form.sections[0].title, { en: "", ar: "الجهاز" });

  const step = withTypeFilled(type, "st1", "en", "Manager").draft!.chain.steps[0];
  assert.deepEqual(step.name, { en: "Manager", ar: "المدير" });
});
