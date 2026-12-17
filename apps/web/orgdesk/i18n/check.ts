// SPDX-License-Identifier: AGPL-3.0-only

// node apps/web/orgdesk/i18n/check.ts [folder]
//
// Every English text of ours needs an Arabic one with the same placeholders. Exits with 1 when one does not.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

type TTexts = { [key: string]: string | TTexts };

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
  ];
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const problems = check(process.argv[2] ?? path.dirname(fileURLToPath(import.meta.url)));
  console.log(problems.join("\n") || "Every text is there in both languages.");
  process.exit(problems.length ? 1 : 0);
}
