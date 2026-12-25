// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { PLAIN_KEYS } from "./plain";
import { reword } from "./words";

test("labels are written small, names are not", () => {
  for (const [from, to] of [
    ["Total Work Items", "Total work items"],
    ["Add State", "Add status"],
    ["Work items by State", "Work items by status"],
    ["Select States", "Select statuses"],
    ["Import from Google Drive", "Import from Google Drive"],
    ["Admin / Manager", "Admin / Manager"],
    ["See the work items of a Cycle in its Workspace.", "See the work items of a cycle in its organization."],
    ["their state of progress", "their state of progress"],
    ["Work item moved successfully!", "Work item moved"],
    ["{name} was canceled.", "{name} was cancelled."],
  ])
    assert.equal(reword("en", from), to);
});

test("each plain sentence belongs to a text that exists", () => {
  for (const id of PLAIN_KEYS) {
    const [namespace, path] = id.split(":");
    for (const language of ["en", "ar"]) {
      const file = fileURLToPath(new URL(`../locales/${language}/${namespace}.json`, import.meta.url));
      assert.ok(existsSync(file), file);
      let found = JSON.parse(readFileSync(file, "utf8"));
      for (const part of path.split(".")) found = found?.[part];
      assert.equal(typeof found, "string", `${language} ${id}`);
    }
  }
});
