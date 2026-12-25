// SPDX-License-Identifier: AGPL-3.0-only

// pnpm --filter=@plane/i18n exec tsx --test ../../apps/web/projectzero/i18n/state-name.test.ts

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { test } from "node:test";
import { setLiteralLanguage } from "./literal";
import {
  labelName,
  labelSearchText,
  otherName,
  shownLabel,
  shownState,
  stateName,
  stateSearchText,
  storedNames,
} from "./state-name";

test("Plane's own names are in the reader's language", () => {
  setLiteralLanguage("ar");
  assert.equal(stateName({ name: "Todo" }), "للتنفيذ");
  setLiteralLanguage("en");
  assert.equal(stateName({ name: "Todo" }), "Todo");
});

test("a name that a person typed stays, also one that differs in a capital letter only", () => {
  setLiteralLanguage("ar");
  for (const name of ["In progress", "DONE", "Waiting for legal", ""]) assert.equal(stateName({ name }), name);
});

test("an Arabic name that a person gave comes first", () => {
  const state = { name: "Todo", name_ar: "في الانتظار" };
  setLiteralLanguage("ar");
  assert.equal(stateName(state), "في الانتظار");
  setLiteralLanguage("en");
  assert.equal(stateName(state), "Todo");
});

test("the server and the web have the same names", () => {
  const file = path.join(import.meta.dirname, "../../../api/projectzero/locale/ar/states.json");
  setLiteralLanguage("ar");
  for (const [name, arabic] of Object.entries(JSON.parse(fs.readFileSync(file, "utf8"))))
    assert.equal(stateName({ name }), arabic);
});

test("a search finds a state by both names, in both languages", () => {
  for (const language of ["ar", "en"]) {
    setLiteralLanguage(language);
    assert.equal(stateSearchText(shownState({ name: "Done" })), "Done مكتمل");
    assert.equal(stateSearchText(shownState({ name: "Shipped", name_ar: "تم الشحن" })), "Shipped تم الشحن");
    assert.equal(stateSearchText({ name: "Waiting for legal" }), "Waiting for legal");
  }
});

test("a shown state follows its changes and the language, and what is stored stays", () => {
  const stored = { id: "1", name: "Done", color: "green" };
  const shown = shownState(stored);
  setLiteralLanguage("ar");
  assert.deepEqual({ ...shown }, { id: "1", name: "مكتمل", color: "green" });
  setLiteralLanguage("en");
  assert.equal(shown.name, "Done");
  stored.name = "Shipped";
  assert.equal(shown.name, "Shipped");
  assert.equal(shownState(stored), shown);
});

test("a label has only the names that people gave", () => {
  setLiteralLanguage("ar");
  assert.equal(labelName({ name: "Done" }), "Done");
  assert.equal(labelName({ name: "Legal", name_ar: "قانوني" }), "قانوني");
  assert.equal(labelName({ name: "Legal", name_ar: "" }), "Legal");
  assert.equal(labelSearchText(shownLabel({ name: "Legal", name_ar: "قانوني" })), "Legal قانوني");
  assert.equal(labelSearchText({ name: "Done" }), "Done");
});

test("the settings show the name for readers of the other language, if a manager gave one", () => {
  const label = shownLabel({ name: "Legal", name_ar: "قانوني" });
  setLiteralLanguage("en");
  assert.deepEqual([label.name, otherName(label)], ["Legal", "قانوني"]);
  setLiteralLanguage("ar");
  assert.deepEqual([label.name, otherName(label)], ["قانوني", "Legal"]);
  assert.equal(otherName(shownState({ name: "Todo" })), "");
});

test("Editing a view in Arabic retains the original English name", () => {
  setLiteralLanguage("ar");
  const view = shownLabel({ name: "My work", name_ar: "عملي" });
  assert.equal(view.name, "عملي");
  assert.deepEqual(storedNames(view), { en: "My work", ar: "عملي" });
  setLiteralLanguage("en");
});
