// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { NOT_BUILT_YET } from "./permissions";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");

test("every permission of the server has a text, or is known as still to come", () => {
  const server = read("../../../api/projectzero/core/permissions.py");
  const keys = [...server.matchAll(/ = "((?:org|dept|project)\.[a-z_.]+)"/g)].map(([, key]) => key);
  assert.ok(keys.length > 30);
  for (const language of ["en", "ar"]) {
    const { permission } = JSON.parse(read(`../i18n/${language}/roles.json`));
    const textOf = (key: string) => key.split(".").reduce((texts, part) => texts?.[part], permission);
    const without = keys.filter((key) => typeof textOf(key) !== "string");
    assert.deepEqual(new Set(without), NOT_BUILT_YET, language);
  }
});
