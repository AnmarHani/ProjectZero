// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import arabic from "@/projectzero/i18n/ar/templates.json";
import { SAVE_AS_KINDS, maySave } from "./kinds";
import { lines } from "./lines";

// Use the same ICU formatter that the app's translation package owns.
const ICU = createRequire(import.meta.resolve("@plane/i18n"))("i18next-icu").default;
const formatter = new ICU({ parseLngForICU: () => "ar-u-nu-latn-ca-gregory" });
formatter.init();
function translate(key: string, values = {}): string {
  const path = key.replace("pz-templates:", "").split(".");
  const text = path.reduce<unknown>((next, part) => (next as Record<string, unknown>)[part], arabic);
  assert.equal(typeof text, "string");
  return formatter.parse(text, values, "ar", "templates", key);
}

test("empty counts do not produce list rows", () => {
  const summary = lines(
    "work_item",
    {
      counts: { items: 0, links: 0 },
      left_out: [{ what: "restricted_values", count: 0, label: "unused" }],
      never_saved: "",
    },
    translate
  );
  assert.deepEqual(summary, { copied: [], omitted: [] });
});
test("Arabic uses singular, dual and many for work items", () => {
  const copied = (items: number) =>
    lines("work_item", { counts: { items }, left_out: [], never_saved: "" }, translate).copied[0]!;
  assert.match(copied(1), /^عنصر عمل واحد/);
  assert.match(copied(2), /^عنصرا عمل/);
  assert.match(copied(11), /^11 عنصر عمل/);
});
test("restricted values only appear when counted, and additional server exclusions stay in order", () => {
  const summary = lines(
    "project",
    {
      counts: { modules: 1, cycles: 2 },
      left_out: [
        { what: "restricted_values", count: 2, label: "unused" },
        { what: "private_teams", count: 1, label: "Private teams" },
      ],
      never_saved: "History",
    },
    translate
  );
  assert.deepEqual(summary.copied.slice(1, 3), ["دورتان", "وحدة واحدة"]);
  assert.deepEqual(summary.omitted, ["قيمتان من حقول مقيّدة", "Private teams", "History"]);
});
test("work item and cycle writers can save, projects need management rights in the source project", () => {
  const source = { id: "issue", title: "Task", projectId: "p" };
  const editor = (permission: string, place: { project: string }) =>
    permission === "project.items.write" && place.project === source.projectId;
  assert.deepEqual(
    SAVE_AS_KINDS.map((kind) => maySave({ ...source, kind }, editor)),
    [true, true, false]
  );
  assert.equal(
    maySave({ ...source, kind: "project" }, (permission) => permission === "project.manage"),
    true
  );
  assert.equal(maySave({ ...source, kind: "work_item", projectId: "other" }, editor), false);
  assert.equal(
    maySave({ ...source, kind: "work_item" }, () => false),
    false
  );
});
