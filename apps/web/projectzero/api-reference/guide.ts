// SPDX-License-Identifier: AGPL-3.0-only

export type TBlock = { kind: "text"; text: string } | { kind: "table"; head: string[]; rows: string[][] };
export type TPart = { id: string; level: number; title: string; blocks: TBlock[] };

/** A line with bars in it, but not those that stand in code. */
const cellsOf = (line: string) =>
  (
    line
      .trim()
      .replace(/^\||\|$/g, "")
      .match(/(?:`[^`]*`|\\\||[^|`])+/g) ?? []
  ).map((cell) => cell.trim().replaceAll("\\|", "|"));

/** Text in Markdown with its tables taken out, because what draws the text knows none. */
export function blocksOf(markdown: string): TBlock[] {
  const blocks: TBlock[] = [];
  let isCode = false;
  for (const line of markdown.split("\n")) {
    const before = blocks.at(-1);
    if (line.startsWith("```")) isCode = !isCode;
    if (!isCode && line.startsWith("|")) {
      if (before?.kind !== "table") blocks.push({ kind: "table", head: cellsOf(line), rows: [] });
      else if (!/^[|\s:-]+$/.test(line)) before.rows.push(cellsOf(line));
    } else if (before?.kind === "text") before.text += `\n${line}`;
    else if (line.trim()) blocks.push({ kind: "text", text: line });
  }
  return blocks;
}

/** The guide by its headings, each with an address that is the same in every language. What stands before the first one
 *  says what the page says itself. */
export function partsOf(markdown: string): TPart[] {
  const parts: { level: number; title: string; lines: string[] }[] = [];
  let isCode = false;
  for (const line of markdown.split("\n")) {
    if (line.startsWith("```")) isCode = !isCode;
    const [, marks, title] = (!isCode && /^(#{2,4}) (.+)$/.exec(line)) || [];
    if (marks) parts.push({ level: marks.length - 1, title, lines: [] });
    else parts.at(-1)?.lines.push(line);
  }
  return parts.map(({ level, title, lines }, at) => ({
    id: `part-${at}`,
    level,
    title,
    blocks: blocksOf(lines.join("\n")),
  }));
}
