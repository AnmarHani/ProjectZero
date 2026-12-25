// SPDX-License-Identifier: AGPL-3.0-only

import fs from "node:fs";
import path from "node:path";
import { parseSync } from "vite";
import { finder, isIn } from "../../../../packages/i18n/src/projectzero/literals/plugin";
import type { TCatalogue } from "../../../../packages/i18n/src/projectzero/literals/plugin";
import { chosen, isWords, scan } from "../../../../packages/i18n/src/projectzero/literals/scan";
import type { TNode } from "../../../../packages/i18n/src/projectzero/literals/scan";

/** Where the English texts of the two apps are. The apps get the packages compiled, with the same texts in them. */
const CODE = [
  "apps/web",
  "apps/admin",
  ...["blocks", "constants", "editor", "services", "utils"].map((name) => `packages/${name}/src`),
];
/** Plane's component library: the folder it stands in, and the one that the catalogue names. */
const LIBRARY = ["apps/web/node_modules/@makeplane/propel/dist", "@makeplane/propel/dist"];
const NOT_CODE =
  /(^|\/)(node_modules|dist|build|public|tests|__tests__|\.react-router|projectzero\/i18n\/(check|literals))[/.-]|\.(test|stories|d|config)\.tsx?$/;

/** Plane's server, whose errors a page passes on to a pop-up. */
const SERVER = ["apps/api/plane/app", "apps/api/plane/utils/permissions"];
const ERROR = /"(?:error|detail)":\s*(f?)"([^"]+)"|ValidationError\(\s*(?:\{\s*\w+\s*:\s*)?(f?)"([^"]+)"/g;

const parse = (code: string, file: string) =>
  parseSync(file, code, { lang: file.endsWith(".ts") ? "ts" : "tsx", sourceType: "module" })
    .program as unknown as TNode;

const allIn = (root: string, folder: string) =>
  fs.existsSync(path.join(root, folder))
    ? fs.readdirSync(path.join(root, folder), { recursive: true, encoding: "utf8" })
    : [];

const filesIn = (root: string, folder: string, name: RegExp) =>
  allIn(root, folder)
    .map((file) => `${folder}/${file.replaceAll(path.sep, "/")}`)
    .filter((file) => name.test(file) && !NOT_CODE.test(file));

const libraryFiles = (root: string) =>
  allIn(root, LIBRARY[0])
    .filter((file) => file.endsWith(".js") && !file.startsWith("icons"))
    .map((file) => `${LIBRARY[1]}/${file.replaceAll(path.sep, "/")}`);

function serverErrors(root: string): [string, string][] {
  return SERVER.flatMap((folder) => filesIn(root, folder, /\.py$/)).flatMap((file) =>
    [...fs.readFileSync(path.join(root, file), "utf8").matchAll(ERROR)].map(([, f1, text1, f2, text2]) => {
      let count = 0;
      const text = text1 ?? text2;
      return [(f1 || f2 ? text.replace(/\{[^{}]*\}/g, () => `{${++count}}`) : text).trim(), file] as [string, string];
    })
  );
}

/** English texts that a person would read on an Arabic page, and entries of the catalogue that nothing needs any more. */
export function checkLiterals(root: string, catalogue: TCatalogue): string[] {
  const { en, places, exceptions } = catalogue;
  const keyOf = finder(catalogue);
  const problems: string[] = [];
  const used = new Set(Object.keys(exceptions.built));
  const usedPlaces = new Set<string>();
  const excepted = new Set<string>();
  const untouched = Object.keys(exceptions.files);

  for (const file of [...CODE.flatMap((folder) => filesIn(root, folder, /\.tsx?$/)), ...libraryFiles(root)]) {
    const code = fs.readFileSync(path.join(root, file.replace(LIBRARY[1], LIBRARY[0])), "utf8");
    const left = untouched.find((place) => isIn(file, [place]));
    const { places: found, compared } = scan(code, file, parse);
    for (const place of chosen(found, (one) => keyOf(one, file) !== undefined)) {
      const at = `${file}:${code.slice(0, place.start).split("\n").length}`;
      const key = keyOf(place, file);
      const isSoft = /^(name|maybe)$/.test(place.kind);
      if (key) used.add(key);
      if (key && (isSoft || key.includes("|")))
        for (const one of places[key]) if (isIn(file, [one])) usedPlaces.add(`${key} in ${one}`);
      if (key && isSoft && compared.has(place.text))
        problems.push(`${at}: "${place.text}" would be translated, but the code compares something with it`);
      if (key && place.early && !place.property && place.kind !== "said") {
        problems.push(
          `${at}: "${place.text}" is read before the language is known. Put it into a property or a function.`
        );
      }
      if (key || !isWords(place)) continue;
      const isData = isSoft && Object.hasOwn(exceptions.data, place.text);
      if (left) excepted.add(left);
      else if (isData || Object.hasOwn(exceptions.texts, place.text)) excepted.add(place.text);
      else problems.push(`${at}: "${place.text}" is in no catalogue`);
    }
  }
  for (const [text, file] of serverErrors(root)) {
    used.add(text);
    if (!Object.hasOwn(en, text)) problems.push(`${file}: "${text}" is in no catalogue`);
  }
  return [
    ...problems,
    ...Object.keys(en)
      .filter((key) => !used.has(key))
      .map((key) => `literals: nothing needs "${key}" any more`),
    ...[...Object.keys(places), ...Object.keys(exceptions.built)]
      .filter((key) => !Object.hasOwn(en, key))
      .map((key) => `literals: "${key}" has a place and no text`),
    ...Object.entries(places)
      .flatMap(([key, paths]) => paths.map((one) => `${key} in ${one}`))
      .filter((one) => !usedPlaces.has(one))
      .map((one) => `literals: nothing needs the place of ${one}`),
    ...[...untouched, ...Object.keys(exceptions.texts), ...Object.keys(exceptions.data)]
      .filter((name) => !excepted.has(name))
      .map((name) => `literals: "${name}" needs no exception any more`),
  ];
}
