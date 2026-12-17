// SPDX-License-Identifier: AGPL-3.0-only

type TName = { en?: string; ar?: string; label?: string };

/** A name that people entered in two languages. If one is missing, the other is better than nothing. */
export function label(name: TName, language: string): string {
  const [first, second] = language === "ar" ? [name.ar, name.en] : [name.en, name.ar];
  return first || second || name.label || "";
}

/** A name inside a sentence. In the other script it would turn the words around it. */
export const isolated = (name: string): string => `\u2068${name}\u2069`;
