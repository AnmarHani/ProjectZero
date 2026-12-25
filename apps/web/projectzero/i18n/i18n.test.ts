// SPDX-License-Identifier: AGPL-3.0-only

// pnpm --filter=@plane/i18n exec tsx --test ../../apps/web/projectzero/i18n/i18n.test.ts

import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { reword } from "@plane/i18n";
import { check, checkPlane, checkUses } from "./check";
import { label } from "./label";
import { setLiteralLanguage, translateLiteral } from "./literal";

const HERE = import.meta.dirname;

/** The problems of a small catalogue with these Arabic texts. */
function problems(arabic: object, english: object = { title: "{count, plural, one {# day} other {{n} days}} left" }) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "i18n-"));
  const write = (file: string, texts: object) => {
    fs.mkdirSync(path.dirname(path.join(folder, file)), { recursive: true });
    fs.writeFileSync(path.join(folder, file), JSON.stringify(texts));
  };
  write("en/a.json", english);
  write("ar/a.json", arabic);
  write("literals/en.json", {});
  write("literals/ar.json", {});
  const found = check(folder);
  fs.rmSync(folder, { recursive: true });
  return found;
}

test("our own texts are complete", () => assert.deepEqual(check(HERE), []));

test("a plural may have more forms in Arabic", () =>
  assert.deepEqual(
    problems({ title: "بقي {count, plural, one {يوم} two {يومان} few {{n} أيام} other {{n} يوم}}" }),
    []
  ));

test("a missing, an unknown and an untranslated text are problems", () => {
  assert.match(problems({})[0], /"title" has no Arabic text/);
  assert.match(problems({ a: { b: "نص" } }, {})[0], /"a.b" has no English text/);
  assert.match(problems({ a: "Two words" }, { a: "Two words" })[0], /still in English/);
});

test("a changed placeholder is a problem, also inside a plural", () => {
  assert.match(problems({ a: "{names}" }, { a: "{name}" })[0], /needs \{name\} and has \{names\}/);
  assert.match(problems({ title: "{count, plural, other {{m} يوم}}" })[0], /needs \{count, n\} and has \{count, m\}/);
});

test("a text that our code asks for and nobody wrote is a problem", () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "i18n-uses-"));
  const write = (file: string, text: string) => {
    fs.mkdirSync(path.dirname(path.join(folder, file)), { recursive: true });
    fs.writeFileSync(path.join(folder, file), text);
  };
  write("ours/a.json", JSON.stringify({ title: "Title", days_one: "One day", days_other: "{n} days" }));
  write("planes/common.json", JSON.stringify({ save: "Save" }));
  write(
    "code/fine.tsx",
    't("save"); t("common:save"); t("pz-a:title"); t("pz-a:days", { n }); t("pz-a:kind." + kind);'
  );
  write("code/wrong.tsx", 't("common.save"); t(open ? "pz-a:title" : "pz-a:close");');
  const found = checkUses([path.join(folder, "code")], path.join(folder, "ours"), path.join(folder, "planes"));
  fs.rmSync(folder, { recursive: true });
  assert.deepEqual(
    found.map((problem) => problem.split(" is asked")[0]),
    ['wrong.tsx: "common.save"', 'wrong.tsx: "pz-a:close"']
  );
});

test("a pop-up is in the language of the page", () => {
  setLiteralLanguage("ar");
  assert.equal(translateLiteral("Link copied"), "تم نسخ الرابط");
  assert.equal(translateLiteral("Something nobody collected"), "Something nobody collected");
  setLiteralLanguage("en");
  assert.equal(translateLiteral("Link copied"), "Link copied");
});

test("names inside a pop-up stay, and Plane's own words do not", () => {
  setLiteralLanguage("ar");
  assert.equal(translateLiteral("Plane (v2) has been archived successfully"), "تمت أرشفة Plane (v2)");
  assert.equal(translateLiteral("Page deleted by Sara"), "حُذف المستند بواسطة Sara");
  assert.match(translateLiteral("The page couldn't be marked private. Please try again."), /«خاص»/);
});

test("a name falls back to the other language", () => {
  assert.equal(label({ en: "IT", ar: "التقنية" }, "ar"), "التقنية");
  assert.equal(label({ en: "IT", ar: "" }, "ar"), "IT");
  assert.equal(label({ label: "IT" }, "en"), "IT");
});

test("Plane's words become ours, and a page of the app stays a page", () => {
  assert.equal(reword("en", "Create your first Page"), "Create your first doc");
  assert.equal(
    reword("en", "Open {page} in {workspace} for a workspace"),
    "Open {page} in {workspace} for an organization"
  );
  assert.equal(
    reword("en", "{count, plural, one {page} other {pages}} added"),
    "{count, plural, one {doc} other {docs}} added"
  );
  assert.equal(reword("en", "Ask your Workspace Admin."), "Ask your org admin.");
  assert.equal(
    reword("en", "Go to page {page}", "accessibility:aria_labels.pagination.go_to_page"),
    "Go to page {page}"
  );
  assert.equal(reword("ar", "في مساحة عملك، لمساحة العمل، والصفحات"), "في مؤسستك، للمؤسسة، والمستندات");
  assert.equal(reword("ar", "نتائج"), "نتائج");
});

test("Plane's messages say what happened, without cheering and begging", () => {
  const calm = {
    "Success!": "Done",
    "Error!": "That did not work",
    "Project created successfully": "Project created",
    "The link has been successfully created": "The link has been created",
    "Something went wrong. Please try again.": "Something went wrong. Try again.",
    "We were unable to modify the estimate, please try again": "We were unable to modify the estimate. Try again",
    "Please select at least one work item": "Select at least one work item",
    "Link copied!": "Link copied",
    "Timezone updated successfully.": "Time zone updated.",
    "Every day at {time} ({timezone}).": "Every day at {time} ({timezone}).",
  };
  for (const [plane, ours] of Object.entries(calm)) assert.equal(reword("en", plane), ours);
  assert.equal(reword("ar", "تم نسخ الرابط!"), "تم نسخ الرابط");
});

test("no text of Plane's says workspace once it is loaded", () => {
  assert.deepEqual(checkPlane(path.join(HERE, "../../../../packages/i18n/src/locales")), []);
});
