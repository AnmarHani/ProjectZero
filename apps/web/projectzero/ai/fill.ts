// SPDX-License-Identifier: AGPL-3.0-only

import { streamEvents } from "./stream";

export type TSide = "en" | "ar";

/** What a text of a form is. The server has a word of context for each. */
export type TFillAbout =
  | "department"
  | "team"
  | "group"
  | "role"
  | "folder"
  | "request_type"
  | "field"
  | "section"
  | "question"
  | "option"
  | "help"
  | "description"
  | "step"
  | "status"
  | "label"
  | "shortcut";

/** One text of a form in both languages. `key` names it in the form, and `max` is the length its field takes. */
export type TFillPair = {
  key: string;
  about: TFillAbout;
  en: string;
  ar: string;
  max?: number;
  context?: { en?: string; ar?: string };
};

export type TFillLine = { n: number; text: string; about: TFillAbout; to: TSide; max: number; context?: string };

export type TFillEvent =
  | { name: "waiting"; data: { position: number } }
  | { name: "line"; data: { n: number; text: string } }
  | { name: "done"; data: { failed: number[] } }
  | { name: "error"; data: { code: string; message: string; failed: number[] } };

/** What the server takes. A longer text, or a line past the last, is counted as not translated. */
export const LONGEST_TEXT = 2000;
export const MOST_LINES = 400;

export const otherSide = (side: TSide): TSide => (side === "en" ? "ar" : "en");

/** The side that a pair would get filled in, or null when it has both texts or neither. */
export function emptySide({ en, ar }: TFillPair): TSide | null {
  const hasEn = !!en.trim();
  const hasAr = !!ar.trim();
  if (hasEn === hasAr) return null;
  return hasEn ? "ar" : "en";
}

/** Only send the relevant question or field name, in the same language as the option being translated. */
const sourceContext = (pair: TFillPair, to: TSide) =>
  Array.from(pair.context?.[otherSide(to)]?.trim() ?? "")
    .slice(0, 255)
    .join("");

/** The lines of a press: one for each pair with text on one side only, numbered by the pair's place. */
export function linesOf(pairs: TFillPair[]): TFillLine[] {
  return pairs.flatMap((pair, index) => {
    const to = emptySide(pair);
    if (!to) return [];
    const context = sourceContext(pair, to);
    return [
      {
        n: index + 1,
        text: pair[otherSide(to)].trim(),
        about: pair.about,
        to,
        max: pair.max ?? 255,
        ...(context ? { context } : {}),
      },
    ];
  });
}

/** (what is sent, what cannot be) */
export function splitLines(lines: TFillLine[]): [TFillLine[], TFillLine[]] {
  const fits = lines.filter(({ text }) => text.length <= LONGEST_TEXT);
  const kept = fits.slice(0, MOST_LINES);
  return [kept, lines.filter((line) => !kept.includes(line))];
}

/**
 * The pair a line of the answer goes to, found by its key because rows may have moved or gone meanwhile. Only while
 * that side is still empty, since the person may have typed there, and the other side still says what was sent.
 */
export function targetOf(pairs: TFillPair[], key: string, asked: TFillLine): TFillPair | null {
  const pair = pairs.find((one) => one.key === key);
  if (!pair || pair[asked.to].trim() || sourceContext(pair, asked.to) !== (asked.context ?? "")) return null;
  return pair[otherSide(asked.to)].trim() === asked.text ? pair : null;
}

export const markOf = (key: string, side: TSide) => `${key}\u0000${side}`;

/** The texts that a press put in and that nobody has changed since. They carry the mark "Proposed by AI". */
export function stillProposed(pairs: TFillPair[], proposed: Record<string, string>): Record<string, string> {
  const kept: Record<string, string> = {};
  for (const pair of pairs) {
    for (const side of ["en", "ar"] as const) {
      const text = proposed[markOf(pair.key, side)];
      if (text !== undefined && pair[side] === text) kept[markOf(pair.key, side)] = text;
    }
  }
  return kept;
}

/** The checked lines of the answer as they come. Aborting the signal stops the AI server. */
export const askFill = (lines: TFillLine[], signal: AbortSignal) =>
  streamEvents<TFillEvent>("/ai/fill", { lines }, signal);
