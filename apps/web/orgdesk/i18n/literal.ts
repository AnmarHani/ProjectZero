// SPDX-License-Identifier: AGPL-3.0-only

import { withProductName } from "@plane/utils";
import ARABIC from "./literals/ar.json";

const TEXTS: Record<string, string> = ARABIC;

/** Texts with a value in them, such as "{1} has been archived". */
const PATTERNS = Object.keys(TEXTS)
  .filter((text) => text.includes("{1}"))
  .map((text) => {
    const literal = text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\\\{\d\\\}/g, "(.+)");
    return [new RegExp(`^${literal}$`), TEXTS[text]] as const;
  });

let arabic = false;

/** Not read from `<html lang>`: before anybody is signed in, React can put the "en" of the empty page back there. */
export function setLiteralLanguage(language: string): void {
  arabic = language === "ar";
}

export const isArabic = (): boolean => arabic;

/** A value is a word of Plane's, such as "private", or a name that a person gave. Names stay as they are. */
const word = (value: string): string => (/^[a-z]+$/.test(value) && TEXTS[value]) || value;

/**
 * A text that Plane wrote in English in its code, in the language of the page. An unknown text stays as it is, because it
 * was translated before or holds something that a person typed.
 */
export function translateLiteral(text: string): string {
  if (TEXTS[text]) return withProductName(arabic ? TEXTS[text] : text);
  if (!arabic) return text;
  for (const [pattern, translation] of PATTERNS) {
    const values = text.match(pattern);
    if (values) return translation.replace(/\{(\d)\}/g, (_, number: string) => word(values[Number(number)]));
  }
  return text;
}
