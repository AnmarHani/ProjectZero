// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPayload, TTemplate, TVariable } from "../services/template.service";
import { availableTemplate, destination, suggestedAnswers, templateNames } from "./assistant";

const variable = (key: string, type: TVariable["type"] = "text"): TVariable => ({ key, name: { en: key }, type });
const payload: TPayload = {
  kind: "work_item",
  format: 1,
  items: [
    { n: 1, title: "{{task}}" },
    { n: 2, title: "Archive", parent: 1 },
  ],
  variables: [variable("task"), { ...variable("city"), name: { en: "City", ar: "المدينة" } }, variable("date", "date")],
};

test("a template suggestion fills the editable name field in the language it was written in", () => {
  assert.deepEqual(templateNames(" Handoff  "), { en: "Handoff", ar: "" });
  assert.deepEqual(templateNames("تسليم 2026"), { en: "", ar: "تسليم 2026" });
});

test("only a published and usable work-item template can start an assistant preview", () => {
  const published = { kind: "work_item", version: { number: 1 }, can: { use: true } } as TTemplate;
  assert.ok(availableTemplate(published));
  assert.ok(!availableTemplate({ ...published, version: null }));
  assert.ok(!availableTemplate({ ...published, hidden: true }));
  assert.ok(!availableTemplate({ ...published, can: { ...published.can, use: false } }));
  assert.ok(!availableTemplate({ ...published, kind: "project" }));
  assert.ok(!availableTemplate({ ...published, kind: "cycle" }));
});

test("a lost project or multiple destinations need an explicit choice", () => {
  assert.equal(destination([]), null);
  assert.equal(destination(["one"]), "one");
  assert.equal(destination(["one"], "lost"), null);
  assert.equal(destination(["one", "two"]), null);
  assert.equal(destination(["one", "two"], "two"), "two");
});

test("only matching editable slots get the task title and translated variable labels", () => {
  const hints = { title: "Review", values: { المدينة: "الرياض", date: "2026-12-01" } };
  assert.deepEqual(suggestedAnswers(payload, hints), {
    values: { task: "Review", city: "الرياض", date: "2026-12-01" },
    skipped: false,
  });
  assert.deepEqual(suggestedAnswers(payload, { title: "مراجعة", values: { City: "Riyadh" } }), {
    values: { task: "مراجعة", city: "Riyadh" },
    skipped: false,
  });
});

test("do not guess people, fixed titles, ambiguous names, invalid dates or unknown fields", () => {
  const fixed = {
    ...payload,
    items: [{ title: "Onboard {{task}}" }],
    variables: [...payload.variables, { ...variable("place"), name: { en: "City" } }, variable("member", "person")],
  };
  assert.deepEqual(
    suggestedAnswers(fixed, {
      title: "Review",
      values: {
        member: "Alex",
        City: "Riyadh",
        date: "2026-02-31",
        "project.name": "Other",
      },
    }),
    { values: {}, skipped: true }
  );
});
