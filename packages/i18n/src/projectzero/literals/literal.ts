// SPDX-License-Identifier: AGPL-3.0-only

import { filled } from "../format";
import { rewordCatalogue } from "../words";

type TTexts = Record<string, string>;

const loaded: Record<string, TTexts> = {};
let language = "en";
let texts: TTexts = {};
let patterns: [RegExp, string][] | undefined;
let read = (): void => {};

/** Loads the texts of a language, before the page changes to it. */
export async function loadLiterals(next: string): Promise<void> {
  loaded[next] ??=
    next === "ar"
      ? (await import("./ar")).default
      : (rewordCatalogue("en", "literal", (await import("./en")).default) as TTexts);
}

/** The page calls it by itself. `given` is for tests, which load no page. */
export function setLiteralLanguage(next: string, given?: TTexts): void {
  if (given) loaded[next] = given;
  language = next;
  texts = loaded[next] ?? {};
  patterns = undefined;
}

/** Not read from `<html lang>`: before anybody is signed in, React can put the "en" of the empty page back there. */
export const isArabic = (): boolean => language === "ar";

/** Called each time a text is read, so that a store can note who has to be drawn again in another language. */
export function onLiteral(listener: () => void): void {
  read = listener;
}

/** Texts with values, such as "{1} has been archived". A short one, such as "by {1}", would fit too much. */
const toPatterns = () =>
  Object.entries(texts)
    .filter(([text]) => text.includes("{1}") && text.replace(/\{\d\}/g, "").trim().length > 9)
    .map(([text, said]): [RegExp, string] => {
      const escaped = text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\\\{\d\\\}/g, "(.+)");
      return [new RegExp(`^${escaped}$`), said];
    });

/** A value is a word of Plane's, such as "private", or a name that a person gave. Names stay as they are. */
const word = (value: string) =>
  isArabic() && /^[a-z]+$/.test(value) && Object.hasOwn(texts, value) ? texts[value] : value;

function shown(value: unknown) {
  if (typeof value === "number") return value;
  // As between tags, where `false` and `null` show nothing.
  if (value === undefined || value === null || typeof value === "boolean") return "";
  // A name in Latin letters would turn the Arabic words around it.
  return isArabic() && /[A-Za-z]/.test(String(value)) ? `\u2068${String(value)}\u2069` : String(value);
}

/**
 * An English text of the code in the language of the page.
 *
 * `plugin.ts` writes calls with a key of the catalogue and `values` for {1}, {2} and so on. Without values it can be any
 * text that a server sent. An unknown one stays as it is: it was translated before, or holds something that a person typed.
 */
export function literal(text: string, values?: unknown[]): string {
  read();
  if (values) return filled(texts[text] ?? text.split("|")[0], values.map(shown), language);
  if (Object.hasOwn(texts, text)) return filled(texts[text], [], language);
  patterns ??= toPatterns();
  for (const [pattern, said] of patterns) {
    const found = pattern.exec(text);
    if (found) return filled(said, found.slice(1).map(word), language);
  }
  return text;
}
