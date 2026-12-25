// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { linesOf, markOf, stillProposed } from "@/projectzero/ai/fill";
import type { TRequestType } from "../types";
import { DraftChanges } from "./draft-changes";
import { typeFillPairs, withTypeFilled } from "./fill-texts";

const type = {
  name: { en: "New laptop", ar: "", label: "New laptop" },
  draft: {
    targets: { urgent: { response: 30, resolution: 120 } },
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
  assert.deepEqual(draft!.targets, type.draft.targets);
  const question = draft!.form.sections[0].questions[0];
  assert.deepEqual(question.label, { en: "Size", ar: "المقاس" });
  assert.deepEqual(question.help, { en: "", ar: "" });
  assert.deepEqual(draft!.form.sections[0].title, { en: "", ar: "الجهاز" });

  const step = withTypeFilled(type, "st1", "en", "Manager").draft!.chain.steps[0];
  assert.deepEqual(step.name, { en: "Manager", ar: "المدير" });
});

test("a translated draft waits through autosave and a failed earlier save, then Keep saves the reviewed text once", () => {
  const waiting = new DraftChanges();
  waiting.add({ admins_can_read: false });
  const earlier = waiting.take()!;
  const proposal = withTypeFilled(type, "q1:label", "ar", "المقاس");
  waiting.add(proposal, true);
  assert.equal(waiting.take(), undefined);
  waiting.retry(earlier);
  waiting.add({ admins_can_read: true });
  assert.equal(waiting.take(), undefined);
  waiting.finishReview(true);
  assert.deepEqual(waiting.take(), { ...proposal, admins_can_read: true });
  assert.equal(waiting.take(), undefined);
});

test("Undo alone writes nothing. Undo after a manual edit saves only the person's text", () => {
  const waiting = new DraftChanges();
  const proposal = withTypeFilled(type, "name", "ar", "حاسوب جديد");
  waiting.add(proposal, true);
  waiting.add(withTypeFilled(type, "name", "ar", ""), true);
  waiting.finishReview(false);
  assert.equal(waiting.take(), undefined);

  waiting.add(proposal, true);
  const typed = withTypeFilled(type, "q1:label", "ar", "المقاس المطلوب");
  waiting.add(typed);
  const current = { ...type, name: { ...type.name, ...proposal.name }, draft: typed.draft! };
  const kept = stillProposed(typeFillPairs(current), {
    [markOf("name", "ar")]: "حاسوب جديد",
    [markOf("q1:label", "ar")]: "المقاس",
  });
  assert.deepEqual(kept, { [markOf("name", "ar")]: "حاسوب جديد" });
  waiting.add(withTypeFilled(current, "name", "ar", ""), true);
  assert.equal(waiting.take(), undefined);
  waiting.finishReview(false);
  assert.deepEqual(waiting.take(), { ...typed, name: { en: type.name.en, ar: "" } });
});
