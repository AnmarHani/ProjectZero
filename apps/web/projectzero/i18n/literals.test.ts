// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import fs from "node:fs";
import { SourceMap } from "node:module";
import os from "node:os";
import path from "node:path";
import { before, test } from "node:test";
import { parseSync, transformWithOxc } from "vite";
import { initPromise, literal, setLiteralLanguage } from "@plane/i18n";
import { finder, literals, translated } from "../../../../packages/i18n/src/projectzero/literals/plugin";
import type { TCatalogue } from "../../../../packages/i18n/src/projectzero/literals/plugin";
import type { TNode } from "../../../../packages/i18n/src/projectzero/literals/scan";
import { checkLiterals } from "./check-literals";

const parse = (code: string, file: string) =>
  parseSync(file, code, { lang: "tsx", sourceType: "module" }).program as unknown as TNode;

function catalogue(ar: Record<string, string>, more: Partial<TCatalogue["exceptions"]> = {}, places = {}): TCatalogue {
  const en = Object.fromEntries(Object.keys(ar).map((key) => [key, key.split("|")[0]]));
  return { en, ar, places, exceptions: { files: {}, texts: {}, data: {}, built: {}, ...more } };
}

const TEXTS = catalogue(
  {
    Save: "حفظ",
    "Save changes": "حفظ التعديلات",
    "Move {1} to {2}": "نقل {1} إلى {2}",
    "{1} day{2}": "{1, plural, one {يوم واحد} two {يومان} few {# أيام} many {# يومًا} other {# يوم}}",
    "by {1}": "بواسطة {1}",
    Code: "الرمز",
    "Code|editor": "شفرة برمجية",
    Points: "النقاط",
  },
  { files: { "web/old": "Nobody opens it." } },
  { "Code|editor": ["packages/editor"], Points: ["web/points.ts"] }
);

const change = (code: string, file = "web/page.tsx") =>
  translated(code, file, { parse, keyOf: finder(TEXTS), literal: "texts" })?.code.replace(/\nimport .*\n$/, "");

/** An element is what it was given. */
const createElement = (_tag: unknown, props: object | null, ...children: unknown[]) => ({ ...props, children });

/** Runs a changed file and gives back what it exports. */
async function run(code: string, file?: string) {
  const { code: js } = await transformWithOxc(change(code, file) ?? code, "page.tsx", { jsx: { runtime: "classic" } });
  // oxlint-disable-next-line no-new-func, no-implied-eval
  return new Function("React", "pz_literal", js.replace("export const out =", "return"))({ createElement }, literal);
}

before(async () => {
  // It sets the language once more when it is done.
  await initPromise;
  setLiteralLanguage("ar", TEXTS.ar);
  setLiteralLanguage("en", TEXTS.en);
});
const inArabic = async (code: string, file?: string) => {
  setLiteralLanguage("ar");
  return run(code, file);
};

test("a text between tags keeps the spaces around it", async () => {
  assert.equal(change("const a = () => <b>Save</b>;"), 'const a = () => <b>{pz_literal("Save")}</b>;');
  const page = await inArabic("export const out = (() => <b>\n  Save{' '}\n  <i>Save changes</i> Save</b>)();");
  assert.deepEqual(page.children, ["حفظ ", { children: ["حفظ التعديلات"] }, " حفظ"]);
});

test("attributes and properties that people read are translated, all others stay", async () => {
  const code = `export const out = (() => <a title="Save" className="Save" id={"Save"} aria-label={x ? "Save" : "no"} />)();`;
  const page = await inArabic(`const x = true; ${code}`);
  assert.deepEqual([page.title, page.className, page.id, page["aria-label"]], ["حفظ", "Save", "Save", "حفظ"]);
  const item = await inArabic(
    `export const out = (() => ({ label: "Save", key: "Save", value: "Save", icon: "Save" }))();`
  );
  assert.deepEqual(item, { label: "حفظ", key: "Save", value: "Save", icon: "Save" });
});

test("a word that the code compares, stores or sends stays", () => {
  for (const code of [
    'if (kind === "Save") go();',
    'switch (kind) { case "Save": go(); }',
    'localStorage.setItem("Save", "Save");',
    'send({ status: "Save" });',
    'const names = new Set(["Save"]);',
    'type T = "Save";',
    'import a from "Save";',
    'const a = { Save: 1 }; a["Save"];',
    'const a = () => <input name="Save" value="Save" />;',
    't("Save");',
    'console.error("Save changes");',
  ])
    assert.equal(change(code), undefined, code);
});

test("a text of a file that is loaded once is read when it is shown", async () => {
  setLiteralLanguage("en");
  const list = await run(
    `const base = [{ key: "a", label: "Save" }]; export const out = { base, more: { title: "Save changes" } };`
  );
  assert.equal(list.base[0].label, "Save");
  setLiteralLanguage("ar");
  assert.equal(list.base[0].label, "حفظ");
  assert.equal(list.more.title, "حفظ التعديلات");
  // A copy that is made while the page is drawn has the text of that moment.
  assert.deepEqual({ ...list.base[0] }, { key: "a", label: "حفظ" });
});

test("a text outside a property of a file that is loaded once stays, and the check says so", () => {
  assert.equal(change("const button = <b>Save</b>;"), undefined);
});

test("values stand where Arabic wants them, and Latin names keep their direction", async () => {
  const move = "export const out = ((a, b) => ({ title: `Move ${a} to ${b}` }))('Sara', 'سارة');";
  assert.equal((await inArabic(move)).title, "نقل \u2068Sara\u2069 إلى سارة");
  const sum = "export const out = ((a, b) => ({ title: 'Move ' + a + ' to ' + b }))(1, 2);";
  assert.equal((await inArabic(sum)).title, "نقل 1 إلى 2");
  setLiteralLanguage("en");
  assert.equal((await run(move)).title, "Move Sara to سارة");
});

test("words and values side by side can be one text with a plural", () => {
  // The formatter of plurals loads in a browser only, so this looks at what it is given.
  const code = 'const a = () => <b>{n} day{n > 1 ? "s" : ""}</b>;';
  assert.equal(change(code), 'const a = () => <b>{pz_literal("{1} day{2}", [n, n > 1 ? "s" : ""])}</b>;');
});

test("a text can be another one in some files, and a file can be left alone", () => {
  const code = "const a = () => <b>Code</b>;";
  assert.match(change(code)!, /pz_literal\("Code"\)/);
  assert.match(change(code, "packages/editor/dist/index.js")!, /pz_literal\("Code\|editor"\)/);
  assert.equal(change("const a = () => <b>Save</b>;", "web/old/page.tsx"), undefined);
});

test("a string that only its place tells to be a text is changed there and nowhere else", () => {
  const code = 'const list = () => [{ name: "Points" }];';
  assert.equal(change(code), undefined);
  assert.match(change(code, "web/points.ts")!, /name: pz_literal\("Points"\)/);
});

test("a word inside a shown text is shown, and the same word beside it is not", () => {
  const next = `const next = is === "Code" ? "Save" : "Code";`;
  assert.equal(
    change(`() => { ${next} show({ label: \`Move \${is ? "Save" : "Code"} to \${place}\` }); }`),
    `() => { ${next} show({ label: pz_literal("Move {1} to {2}", [is ? pz_literal("Save") : pz_literal("Code"), place]) }); }`
  );
  assert.equal(change('() => ({ unit: "Save" })'), undefined);
});

test("a text that is in no catalogue stays", () => {
  assert.equal(change('const a = () => <b title="Something new">Something else</b>;'), undefined);
});

test("compiled files of the packages are read by the same rules", async () => {
  const code = `const a = (n) => jsxs("b", { title: "Save", children: [jsx("i", {}), " by ", n] });`;
  const out = change(code, "packages/blocks/dist/index.js")!;
  assert.match(out, /title: pz_literal\("Save"\)/);
  assert.match(out, /" " \+ pz_literal\("by \{1\}", \[n\]\)/);
});

test("the plugin changes the two apps, the compiled packages and the component library, and nothing else", () => {
  const changes = (id: string) => literals().transform.filter.id.some((pattern) => pattern.test(`/home/me/repo/${id}`));
  for (const id of [
    "apps/web/app/root.tsx",
    "apps/admin/app/page.tsx?route-chunk=main",
    "packages/blocks/dist/toast/index.js",
    "node_modules/.pnpm/@makeplane+propel@1/node_modules/@makeplane/propel/dist/components/dialog/dialog.js",
  ])
    assert.ok(changes(id), id);
  for (const id of [
    "apps/space/app/root.tsx",
    "apps/web/app/root.css",
    "apps/web/node_modules/react/index.js",
    "packages/i18n/dist/index.js",
    "node_modules/.pnpm/@makeplane+propel@1/node_modules/@makeplane/propel/dist/icons/search.js",
  ])
    assert.ok(!changes(id), id);
});

test("every line stays where it was, and the map leads back to it", () => {
  const code = [
    "const list = [",
    "  {",
    '    label: "Save",',
    "  },",
    "];",
    "const page = (a, b) => (",
    "  <p title={`Move ${a}",
    " to ${b}`}>",
    "    Save",
    "    changes",
    "    {fail(a)}",
    "  </p>",
    ");",
  ].join("\n");
  const result = translated(code, "web/page.tsx", { parse, keyOf: finder(TEXTS), literal: "texts" })!;
  const map = new SourceMap({ ...result.map, file: "", sourceRoot: "" });
  const lines = result.code.split("\n");
  for (const word of ["list", "page", "fail"]) {
    const line = lines.findIndex((text) => text.includes(word));
    const { originalLine, originalColumn } = map.findEntry(line, lines[line].indexOf(word)) as {
      originalLine: number;
      originalColumn: number;
    };
    assert.equal(originalLine, line);
    assert.ok(code.split("\n")[originalLine].slice(originalColumn).startsWith(word), word);
  }
});

test("the check names a text without a translation, an entry without a text, and an exception without a use", (context) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "literals-"));
  context.after(() => fs.rmSync(root, { recursive: true }));
  const library = path.join(root, "apps/web/node_modules/@makeplane/propel/dist");
  fs.mkdirSync(library, { recursive: true });
  fs.writeFileSync(path.join(library, "faces.js"), "const label = own ?? `${count} more`;");
  fs.writeFileSync(
    path.join(root, "apps/web/page.tsx"),
    'const early = <b>Save</b>;\nconst a = () => <b title="Something new">Fax<i>Save</i></b>;\nsend({ name: "Time" });\nconst b = is === "Points" ? { name: "Points" } : a;'
  );
  const texts = { Save: "حفظ", Gone: "ذهب", Points: "النقاط" };
  const places = { Points: ["apps/web/page.tsx", "apps/web/old.tsx"] };
  const exceptions = { texts: { Fax: "A trap.", Old: "Gone." }, data: { Time: "Sent." } };
  assert.deepEqual(checkLiterals(root, catalogue(texts, exceptions, places)), [
    'apps/web/page.tsx:1: "Save" is read before the language is known. Put it into a property or a function.',
    'apps/web/page.tsx:2: "Something new" is in no catalogue',
    'apps/web/page.tsx:4: "Points" would be translated, but the code compares something with it',
    '@makeplane/propel/dist/faces.js:1: "{1} more" is in no catalogue',
    'literals: nothing needs "Gone" any more',
    "literals: nothing needs the place of Points in apps/web/old.tsx",
    'literals: "Old" needs no exception any more',
  ]);
});
