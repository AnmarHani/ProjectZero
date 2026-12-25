// SPDX-License-Identifier: AGPL-3.0-only

export type TPiece = { text: string; isName: boolean };
type TRows<Kind extends string> = { kind: Kind; rows: TPiece[][] };
export type TBlock = { kind: "text"; pieces: TPiece[] } | TRows<"steps"> | TRows<"list">;

/** Splits off the names of buttons and pages, which stand between two asterisks. In a code such as 4** they are text. */
const piecesOf = (text: string): TPiece[] =>
  text
    .split(/\*\*(\S(?:[^*]*[^\s*])?)\*\*/)
    .map((piece, at) => ({ text: piece, isName: at % 2 === 1 }))
    .filter(({ text: piece }) => piece);

const ROWS = [
  ["steps", /^\d+\. /],
  ["list", /^- /],
] as const;

/** The body of a help article as blocks. It knows paragraphs, numbered steps, lists and names, and nothing else. */
export function blocksOf(body: string): TBlock[] {
  return body
    .split(/\n\s*\n/)
    .filter((part) => part.trim())
    .map((part): TBlock => {
      const lines = part.trim().split("\n");
      const [kind, mark] = ROWS.find(([, start]) => lines.every((line) => start.test(line))) ?? [];
      if (!kind) return { kind: "text", pieces: piecesOf(lines.join(" ")) };
      return { kind, rows: lines.map((line) => piecesOf(line.replace(mark!, ""))) };
    });
}
