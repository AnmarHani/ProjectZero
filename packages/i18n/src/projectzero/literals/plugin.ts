// SPDX-License-Identifier: AGPL-3.0-only

import fs from "node:fs";
import path from "node:path";
import { chosen, scan } from "./scan";
import type { TNode, TParse, TPlace } from "./scan";

/**
 * The data beside this file. A key is the English text of the code, with {1}, {2} and so on for its values. Where one
 * text needs two translations, `|` and a word of our choice follow it in the key of the second one.
 */
export type TCatalogue = {
  en: Record<string, string>;
  ar: Record<string, string>;
  /** Files and folders. A key with `|` counts only there. Any other key counts wherever the code shows a text, and there
   *  also for strings that nothing but a look into the code tells to be texts. */
  places: Record<string, string[]>;
  exceptions: {
    /** Files and folders that stay as they are, each with its reason. */
    files: Record<string, string>;
    /** Texts that stay as they are, each with its reason. */
    texts: Record<string, string>;
    /** Strings that look like a text and are none, such as a name that the server gets. Shown elsewhere they are texts. */
    data: Record<string, string>;
    /** Keys that reach a page although the code does not hold them as one text, each with where they come from. */
    built: Record<string, string>;
  };
};

const HERE = import.meta.dirname;
const ROOT = path.resolve(HERE, "../../../../..");
const NAME = "pz_literal";

export function readCatalogue(folder: string = HERE): TCatalogue {
  const read = (file: string) => JSON.parse(fs.readFileSync(path.join(folder, `${file}.json`), "utf8"));
  return { en: read("en"), ar: read("ar"), places: read("places"), exceptions: read("exceptions") };
}

export const isIn = (file: string, paths: string[]): boolean =>
  paths.some((place) => file === place || file.startsWith(`${place}/`));

/** Finds the key of a text in a file. */
export function finder({ en, places, exceptions }: TCatalogue): (place: TPlace, file: string) => string | undefined {
  const variants = new Map<string, string[]>();
  for (const key of Object.keys(places)) {
    const [text, variant] = key.split("|");
    if (variant) variants.set(text, [...(variants.get(text) ?? []), key]);
  }
  const untouched = Object.keys(exceptions.files);
  return ({ text, kind }, file) => {
    if (isIn(file, untouched)) return undefined;
    const own = variants.get(text)?.find((key) => isIn(file, places[key]));
    if (own) return own;
    if (!Object.hasOwn(en, text)) return undefined;
    return /^(tag|shown|said)$/.test(kind) || isIn(file, places[text] ?? []) ? text : undefined;
  };
}

/** `order` tells which of two insertions at one spot is first: ends from the inside out, then beginnings. */
type TEdit = { start: number; end: number; text: string; order: number };

const BASE64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

function vlq(value: number): string {
  let [rest, text] = [value < 0 ? (-value << 1) | 1 : value << 1, ""];
  do {
    const digit = rest & 31;
    rest >>>= 5;
    text += BASE64[rest ? digit | 32 : digit];
  } while (rest);
  return text;
}

/** Edits never add or remove a line, so a line stays itself and only the columns move. */
function sourceMap(code: string, edits: TEdit[], file: string) {
  let [line, column, lineStart, lastLine, lastColumn, lastOut] = [0, 0, 0, 0, 0, 0];
  const mappings: string[][] = [[]];
  const mark = (at: number) => {
    const place = `${vlq(column - lastOut)}A${vlq(line - lastLine)}${vlq(at - lineStart - lastColumn)}`;
    mappings.at(-1)!.push(place);
    [lastOut, lastLine, lastColumn] = [column, line, at - lineStart];
  };
  const pass = (from: number, to: number) => {
    for (const { 0: piece, index } of code.slice(from, to).matchAll(/\n|\w+|[^\w\n]/g)) {
      if (piece === "\n") {
        mappings.push([]);
        [line, column, lineStart, lastOut] = [line + 1, 0, from + index + 1, 0];
      } else {
        mark(from + index);
        column += piece.length;
      }
    }
  };
  let at = 0;
  for (const { start, end, text } of edits) {
    pass(at, start);
    mark(start);
    const lines = text.split("\n");
    const removed = code.slice(start, end);
    if (lines.length > 1) {
      mappings.push(...lines.slice(1).map(() => []));
      line += lines.length - 1;
      lineStart = start + removed.lastIndexOf("\n") + 1;
      [column, lastOut] = [0, 0];
    }
    column += lines.at(-1)!.length;
    at = end;
  }
  pass(at, code.length);
  return { version: 3 as const, sources: [file], names: [], mappings: mappings.join(";"), sourcesContent: [code] };
}

const newLines = (text: string) => "\n".repeat(text.split("\n").length - 1);

/** The file with its texts replaced by calls of `literal`, or nothing when it has none. */
export function translated(
  code: string,
  file: string,
  { parse, keyOf, literal }: { parse: TParse; keyOf: ReturnType<typeof finder>; literal: string }
) {
  const edits: TEdit[] = [];
  const getters = new Set<number>();
  const places = chosen(scan(code, file, parse).places, (place) => keyOf(place, file) !== undefined);
  for (const [i, place] of places.entries()) {
    const key = keyOf(place, file);
    if (key === undefined || place.kind === "said" || (place.early && !place.property)) continue;
    const { start, end, values, before, after, bare, property } = place;
    // The lines of the replaced code stay, or a stack trace would name the wrong ones.
    const parts = [start, ...values.flatMap((value) => [value.start, value.end]), end];
    const between = (index: number) => newLines(code.slice(parts[index], parts[index + 1]));
    const open = `${bare ? "{" : ""}${before && `${JSON.stringify(before)} + `}`;
    const close = `${after && ` + ${JSON.stringify(after)}`}${bare ? "}" : ""}`;
    // In a longer sum or beside other operators the two pluses need brackets.
    const group = !bare && (before || after);
    const first = `${group ? "(" : ""}${open}${NAME}(${JSON.stringify(key)}`;
    const last = `)${close}${group ? ")" : ""}`;
    if (values.length) {
      edits.push({ start, end: values[0].start, text: `${first}, [${between(0)}`, order: i });
      values.slice(1).forEach((value, k) => {
        edits.push({ start: values[k].end, end: value.start, text: `, ${between(2 * k + 2)}`, order: -1 - i });
      });
      const tail = `]${between(parts.length - 2)}${last}`;
      edits.push({ start: values.at(-1)!.end, end, text: tail, order: -1 - i });
    } else {
      edits.push({ start, end, text: `${first}${between(0)}${last}`, order: i });
    }
    if (property && !getters.has(property.start)) {
      getters.add(property.start);
      const lines = newLines(code.slice(property.start, property.value));
      edits.push({
        start: property.start,
        end: property.value,
        text: `get ${property.name}() { return (${lines}`,
        order: i,
      });
      edits.push({ start: property.end, end: property.end, text: ") }", order: 0 });
    }
  }
  if (!edits.length) return undefined;
  edits.sort((a, b) => a.start - b.start || a.end - b.end || a.order - b.order);
  // Imports count wherever they stand. At the end it moves no line.
  const own = `\nimport { literal as ${NAME} } from ${JSON.stringify(literal)};\n`;
  edits.push({ start: code.length, end: code.length, text: own, order: 0 });
  let [text, at] = ["", 0];
  for (const edit of edits) {
    text += code.slice(at, edit.start) + edit.text;
    at = edit.end;
  }
  return { code: text + code.slice(at), map: sourceMap(code, edits, file) };
}

const APPS =
  /\/(apps\/(web|admin)|packages\/(?!i18n\/)[\w-]+\/dist)\/(?!.*node_modules\/)[^?]*\.(tsx?|m?js)(\?(route-chunk=|__react-router)[^?]*)?$/;
/** Plane's component library, which has a few texts of its own, such as "Discard changes?". */
const LIBRARY = /\/node_modules\/(@makeplane\/propel\/dist\/(?!icons\/)[^?]*\.js)$/;

/**
 * Gives the English texts that stand in the code to `literal`, for Vite.
 *
 * Plane has more than a thousand of them in its components. Changing each of those files would make every new release
 * of Plane a conflict, so they are changed on their way into the app, by the catalogue beside this file.
 */
export function literals() {
  const options = { keyOf: finder(readCatalogue()), literal: path.join(ROOT, "packages/i18n/dist/index.js") };
  return {
    name: "projectzero:literals",
    enforce: "pre" as const,
    transform: {
      filter: { id: [APPS, LIBRARY] },
      handler(
        this: { parse: (code: string, options: { lang: "ts" | "tsx" | "jsx" }) => unknown },
        code: string,
        id: string
      ) {
        const file = LIBRARY.exec(id)?.[1] ?? path.relative(ROOT, id.split("?")[0]).replaceAll(path.sep, "/");
        const lang = (/\.(tsx?)$/.exec(file)?.[1] ?? "jsx") as "ts" | "tsx" | "jsx";
        return translated(code, file, { ...options, parse: (source) => this.parse(source, { lang }) as TNode });
      },
    },
  };
}
