// SPDX-License-Identifier: AGPL-3.0-only

export type TColor = "text" | "string" | "word" | "value" | "note";
export type TPiece = { text: string; color: TColor };

const WORDS = {
  curl: "curl",
  python: "import|with|open|as|print",
  javascript: "import|from|const|await|if|throw|new",
  json: "",
};
export type TColored = keyof typeof WORDS;

/** Code in pieces with a color each. It knows what our own examples have in them, and is no parser. */
export function piecesOf(code: string, language: TColored): TPiece[] {
  const words = WORDS[language];
  const parts = [
    // A `#` begins a note only at the start of a line, so that a color such as "#fff" stays a text.
    String.raw`(?<note>^(?:#|\/\/).*$)`,
    // In curl, a text goes on over several lines and has no signs that are masked.
    language === "curl"
      ? String.raw`(?<string>'[^']*'|"[^"]*")`
      : String.raw`(?<string>f?"(?:[^"\\\n]|\\.)*"|\`[^\`]*\`)`,
    String.raw`(?<value>(?<![\w.-])(?:-?\d+(?:\.\d+)?|true|false|null|True|False|None)(?![\w.-]))`,
    ...(words ? [String.raw`(?<word>(?<![\w.-])(?:${words})(?![\w-])|(?<=\s)-{1,2}[A-Za-z][\w-]*(?=\s))`] : []),
  ];
  const pieces: TPiece[] = [];
  let at = 0;
  for (const { 0: text, index, groups = {} } of code.matchAll(new RegExp(parts.join("|"), "gm"))) {
    if (index > at) pieces.push({ text: code.slice(at, index), color: "text" });
    const color = (Object.keys(groups).find((name) => groups[name] !== undefined) ?? "text") as TColor;
    pieces.push({ text, color });
    at = index + text.length;
  }
  if (at < code.length) pieces.push({ text: code.slice(at), color: "text" });
  return pieces;
}
