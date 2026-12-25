// SPDX-License-Identifier: AGPL-3.0-only

// node apps/web/projectzero/i18n/check.ts [folder]
//
// Every English text of ours needs an Arabic one with the same placeholders, every text that our code asks for has to be
// there, and every English text that stands in the code itself has to be in the catalogue `literals`. Exits with 1 when
// something is missing.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { rewordCatalogue, setLiteralLanguage } from "@plane/i18n";
import { readCatalogue } from "../../../../packages/i18n/src/projectzero/literals/plugin";
import { checkLiterals } from "./check-literals";

// Nothing loads the texts of the code here, as a page does. The tests beside this file read them.
setLiteralLanguage("ar", readCatalogue().ar);
setLiteralLanguage("en");

type TTexts = { [key: string]: string | TTexts };

/** What a person reads must say "organization" («المؤسسة») and "docs" («المستندات»), never these. */
const NOT_OURS = /workspace|مساحة العمل|مساحات العمل|مساحة عمل|مساحات عمل/i;

/** Texts of Plane's that may still say it: another product's workspace, or a screen nobody can open. */
const ALLOWED = [/^integration:(slack|sentry)_integration\./, /^workspace-settings:.*\.applications\./];

const PLURAL = /^(plural|select|selectordinal)$/;

/** The names of all placeholders, also of those inside the branches of a plural. */
function placeholders(text: string): string {
  const names = new Set<string>();

  // `at` is the position after an opening bracket. Both return the position of the closing one.
  function placeholder(at: number): number {
    const [all, name, type] = /^\s*(\w+)\s*(?:,\s*(\w+)\s*,?)?/.exec(text.slice(at)) ?? ["", "", ""];
    if (name) names.add(name);
    let i = at + all.length;
    while (i < text.length && text[i] !== "}") {
      i = text[i] === "{" ? (PLURAL.test(type ?? "") ? message(i + 1) : placeholder(i + 1)) + 1 : i + 1;
    }
    return i;
  }
  function message(at: number): number {
    let i = at;
    while (i < text.length && text[i] !== "}") i = text[i] === "{" ? placeholder(i + 1) + 1 : i + 1;
    return i;
  }

  for (let i = 0; i < text.length; i++) i = message(i);
  const sorted = [...names];
  sorted.sort();
  return sorted.join(", ");
}

function flat(texts: TTexts, prefix = ""): [string, string][] {
  return Object.entries(texts).flatMap(([key, value]) =>
    typeof value === "string" ? [[prefix + key, value] as [string, string]] : flat(value, `${prefix}${key}.`)
  );
}

function compare(file: string, english: TTexts, arabic: TTexts): string[] {
  const ar = new Map(flat(arabic));
  const en = new Map(flat(english));
  const problems = [...ar.keys()].filter((key) => !en.has(key)).map((key) => `${file}: "${key}" has no English text`);
  for (const [key, text] of en) {
    const translation = ar.get(key);
    if (!translation) problems.push(`${file}: "${key}" has no Arabic text`);
    else if (translation === text && text.includes(" ")) problems.push(`${file}: "${key}" is still in English`);
    else if (placeholders(translation) !== placeholders(text)) {
      problems.push(`${file}: "${key}" needs {${placeholders(text)}} and has {${placeholders(translation)}}`);
    }
  }
  return problems;
}

/** The texts of `texts` that hold a word we do not use. `id` leads each key, as `namespace:`. */
function wording(texts: TTexts, id: string, file = id): string[] {
  return flat(texts)
    .filter(
      ([key, text]) =>
        NOT_OURS.test(text.replace(/\{\w+\}|workspace-name/g, "")) && !ALLOWED.some((rule) => rule.test(id + key))
    )
    .map(([key]) => `${file}${key} says "workspace"`);
}

/** Plane's catalogues, after they are reworded the way the app loads them. */
export function checkPlane(locales: string): string[] {
  return ["en", "ar"].flatMap((language) =>
    fs.readdirSync(path.join(locales, language)).flatMap((file) => {
      const namespace = file.replace(".json", "");
      const texts = JSON.parse(fs.readFileSync(path.join(locales, language, file), "utf8")) as TTexts;
      return wording(rewordCatalogue(language, namespace, texts), `${namespace}:`, `${language}/${namespace}:`);
    })
  );
}

export function check(folder: string): string[] {
  const read = (file: string): TTexts => JSON.parse(fs.readFileSync(path.join(folder, file), "utf8")) as TTexts;
  const files = (language: string) =>
    fs.readdirSync(path.join(folder, language)).filter((file) => file.endsWith(".json"));
  const [english, arabic] = [files("en"), files("ar")];
  return [
    ...english.filter((file) => !arabic.includes(file)).map((file) => `ar/${file} does not exist`),
    ...arabic.filter((file) => !english.includes(file)).map((file) => `en/${file} does not exist`),
    ...english
      .filter((file) => arabic.includes(file))
      .flatMap((file) => compare(file, read(`en/${file}`), read(`ar/${file}`))),
    ...compare("literals", read("literals/en.json"), read("literals/ar.json")),
    ...[...english, ...arabic.filter((file) => !english.includes(file))].flatMap((file) =>
      ["en", "ar"].flatMap((language) =>
        fs.existsSync(path.join(folder, language, file))
          ? wording(read(`${language}/${file}`), `${language}/${file}:`)
          : []
      )
    ),
    ...wording(read("literals/ar.json"), "literals/ar:"),
  ];
}

const PLURALS = ["_zero", "_one", "_two", "_few", "_many", "_other"];

/** The keys that our code names and no catalogue has: a page would show the key itself. Keys put together from parts are
 *  not checked. */
export function checkUses(code: string[], ours: string, planes: string): string[] {
  const keysIn = (file: string) => flat(JSON.parse(fs.readFileSync(file, "utf8")) as TTexts).map(([key]) => key);
  const catalogues = (folder: string) => fs.readdirSync(folder).filter((file) => file.endsWith(".json"));
  const known = new Set([
    ...catalogues(planes).flatMap((file) =>
      keysIn(path.join(planes, file)).flatMap((key) => [key, `${file.replace(".json", "")}:${key}`])
    ),
    ...catalogues(ours).flatMap((file) =>
      keysIn(path.join(ours, file)).map((key) => `pz-${file.replace(".json", "")}:${key}`)
    ),
  ]);
  return code.flatMap((folder) =>
    fs
      .readdirSync(folder, { recursive: true, encoding: "utf8" })
      .filter((file) => /\.tsx?$/.test(file) && !/^i18n|\.test\.ts$/.test(file))
      .flatMap((file) =>
        [
          ...fs
            .readFileSync(path.join(folder, file), "utf8")
            .matchAll(/\bt\(\s*"([\w.:-]+)"(?=\s*[,)])|"(pz-[\w-]+:[\w.-]*\w)"(?!\s*\+)/g),
        ]
          .map((found) => found[1] ?? found[2])
          .filter((key) => !known.has(key) && !PLURALS.some((ending) => known.has(key + ending)))
          .map((key) => `${file}: "${key}" is asked for and does not exist`)
      )
  );
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const here = path.dirname(fileURLToPath(import.meta.url));
  const planes = path.join(here, "../../../../packages/i18n/src/locales");
  const code = [path.join(here, ".."), path.join(here, "../../app/(projectzero)")];
  const problems = [
    ...check(process.argv[2] ?? here),
    ...(process.argv[2]
      ? []
      : [
          ...checkPlane(planes),
          ...checkUses(code, `${here}/en`, `${planes}/en`),
          ...checkLiterals(path.join(here, "../../../.."), readCatalogue()),
        ]),
  ];
  console.log(problems.join("\n") || "Every text is there in both languages.");
  process.exit(problems.length ? 1 : 0);
}
