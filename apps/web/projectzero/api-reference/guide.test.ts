// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { blocksOf, partsOf } from "./guide";

test("the guide is split at its headings, and signs in code are no headings", () => {
  const parts = partsOf("Hello.\n\n## Lists\n\n```\n## not one\n| nor this |\n```\n\n### Pages\n\nOne.");
  assert.deepEqual(
    parts.map(({ id, level, title }) => [id, level, title]),
    [
      ["part-0", 1, "Lists"],
      ["part-1", 2, "Pages"],
    ]
  );
  assert.deepEqual(
    parts[0].blocks.map(({ kind }) => kind),
    ["text"]
  );
});

test("a table has a head and rows, also with bars in its code", () => {
  const [before, table, after] = blocksOf(
    "Types:\n\n| Type | Value |\n|---|---|\n| `a|b` | one \\| two |\n| `c` | - |\n\nEnd."
  );
  assert.deepEqual(table, {
    kind: "table",
    head: ["Type", "Value"],
    rows: [
      ["`a|b`", "one | two"],
      ["`c`", "-"],
    ],
  });
  assert.equal(before.kind, "text");
  assert.equal(after.kind === "text" && after.text.trim(), "End.");
});
