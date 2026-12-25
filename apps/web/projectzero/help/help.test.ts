// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { blocksOf } from "./body";
import { fitting } from "./fits";
import { HelpStore } from "./help.store";

const ARTICLES = [
  { key: "docs", places: ["docs", "projects/*/pages"] },
  { key: "time", places: ["profile/*/time"] },
  { key: "work", places: ["profile/*"] },
  { key: "none", places: [] },
];
const at = (pathname: string, most = 5) => fitting(ARTICLES, pathname, most).map(({ key }) => key);

test("a page offers what fits it, the closest first", () => {
  assert.deepEqual(at("/cedar/profile/7/time/"), ["time", "work"]);
  assert.deepEqual(at("/cedar/profile/7/time/", 1), ["time"]);
  assert.deepEqual(at("/cedar/projects/3/pages/9"), ["docs"]);
  assert.deepEqual(at("/cedar/projects/3/issues"), []);
  assert.deepEqual(at("/docs/"), [], "the first part is the organization");
});

test("a body has paragraphs, steps and names", () => {
  assert.deepEqual(blocksOf("First.\n\n1. Open **Settings**.\n2. Press **Save** now.\n\nGood."), [
    { kind: "text", pieces: [{ text: "First.", isName: false }] },
    {
      kind: "steps",
      rows: [
        [
          { text: "Open ", isName: false },
          { text: "Settings", isName: true },
          { text: ".", isName: false },
        ],
        [
          { text: "Press ", isName: false },
          { text: "Save", isName: true },
          { text: " now.", isName: false },
        ],
      ],
    },
    { kind: "text", pieces: [{ text: "Good.", isName: false }] },
  ]);
});

test("a body has lists, and the stars of a code are no name", () => {
  assert.deepEqual(blocksOf("- **Success**\n- Failed\n\nPress **Add** for 4** or *04. **A b** too."), [
    { kind: "list", rows: [[{ text: "Success", isName: true }], [{ text: "Failed", isName: false }]] },
    {
      kind: "text",
      pieces: [
        { text: "Press ", isName: false },
        { text: "Add", isName: true },
        { text: " for 4** or *04. ", isName: false },
        { text: "A b", isName: true },
        { text: " too.", isName: false },
      ],
    },
  ]);
});

test("the panel finds its way back to the start", () => {
  const help = new HelpStore();
  help.open({ article: "inbox" });
  help.go("contact");
  assert.equal(help.view, "contact");
  help.back();
  assert.deepEqual(help.view, { article: "inbox" });
  help.back();
  help.back();
  assert.deepEqual([help.view, help.canGoBack, help.isOpen], ["start", false, true]);
});

test("every article of the catalogue has a drawing", () => {
  const read = (path: string) => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf-8"));
  const { drawings } = read("../i18n/en/help.json");
  const { groups } = read("../../../api/projectzero/ai/assistant/help/catalogue.json");
  for (const group of groups as { articles: Record<string, { picture: string }> }[])
    for (const [key, { picture }] of Object.entries(group.articles)) assert.ok(picture in drawings, key);
});
