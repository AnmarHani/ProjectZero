/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

export type Token = { text: string } | { expr: string; key?: string };

/** Expressions belong to the server. Recognize a single variable without changing the spelling of the text. */
export function split(text: string): Token[] {
  const tokens: Token[] = [];
  let cursor = 0;
  for (const match of text.matchAll(/\{\{([^{}]+)\}\}/g)) {
    if (match.index > cursor) tokens.push({ text: text.slice(cursor, match.index) });
    const key = match[1].trim();
    tokens.push(/^[a-z][a-z0-9_]{0,29}$/.test(key) ? { expr: match[0], key } : { expr: match[0] });
    cursor = match.index + match[0].length;
  }
  if (cursor < text.length) tokens.push({ text: text.slice(cursor) });
  return tokens;
}

export const join = (tokens: Token[]) => tokens.map((token) => ("text" in token ? token.text : token.expr)).join("");

export function menuPosition(text: string, at: number, slash = false) {
  const left = text.slice(0, at);
  if (left.endsWith("{{")) return 2;
  if (slash && /(^|\s)\/$/.test(left)) return 1;
  return 0;
}
