// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { inBraces, tokens } from "./names";

type TWord = { kind: "field" | "function"; start: number; end: number; prefix: string };

export function wordAt(text: string, caret: number): TWord | undefined {
  for (const { kind, start, end, closed } of tokens(text)) {
    if (start >= caret) break;
    if (end < caret || (closed && end === caret)) continue;
    if (kind === "text") return;
    // An opening brace typed in the middle of a call has no matching end yet.
    const complete = closed && !text.slice(caret, end).includes("{");
    return { kind, start, end: complete ? end : caret, prefix: text.slice(start + 1, caret).replaceAll("}}", "}") };
  }
  const prefix = /[a-z_][a-z_0-9]*$/i.exec(text.slice(0, caret))?.[0];
  if (!prefix) return;
  const suffix = /^[a-z_0-9]*/i.exec(text.slice(caret))?.[0] ?? "";
  return { kind: "function", start: caret - prefix.length, end: caret + suffix.length, prefix };
}

export function suggest(word: TWord, fields: string[], functions: string[]) {
  const prefix = word.prefix.toLowerCase();
  return (word.kind === "field" ? fields : functions).filter((name) => name.toLowerCase().startsWith(prefix));
}

export function insert(text: string, { start, end, kind }: Omit<TWord, "prefix">, name: string) {
  const suffix = text.slice(end);
  const addBrackets = kind === "function" && !suffix.startsWith("(");
  const value = kind === "field" ? inBraces(name) : addBrackets ? `${name}()` : name;
  const caret = start + value.length - (addBrackets && name !== "TODAY" ? 1 : 0);
  return { text: text.slice(0, start) + value + suffix, caret };
}
