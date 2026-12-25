/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { emptyDraft } from "../draft";
import { variablePairs, putTranslation } from "./translation";

test("one pass offers names, help and labels across variables and preserves keys, answers and later edits", () => {
  const doc = emptyDraft("work_item");
  doc.variables = [
    {
      key: "size",
      type: "choice",
      name: { en: "Size" },
      help: { ar: "اختر المقاس" },
      options: [{ key: "large", name: { en: "Large" } }],
      default: "large",
    },
    { key: "customer", type: "text", name: { ar: "العميل" } },
  ];
  const pairs = variablePairs(doc.variables);
  assert.deepEqual(
    pairs.map((pair) => pair.key),
    ["size.name", "size.help", "size.option.large", "customer.name", "customer.help"]
  );
  assert.equal(pairs[2].context?.en, "Size");
  const named = putTranslation(doc, "size.name", "ar", "المقاس");
  const filled = putTranslation(named, "size.option.large", "ar", "كبير");
  assert.deepEqual(filled.variables[0].options?.[0], { key: "large", name: { en: "Large", ar: "كبير" } });
  assert.equal(filled.variables[0].default, "large");
  assert.equal(filled.variables[0].name.ar, "المقاس");
  assert.equal(doc.variables[0].name.ar, undefined);
  assert.equal(putTranslation(doc, "removed.name", "ar", "تجربة"), doc);
});
