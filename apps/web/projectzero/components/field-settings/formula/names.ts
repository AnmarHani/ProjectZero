// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

export type TReference = { id: string; name: string; scope: string };

const fold = (text: string) => text.trim().toLowerCase();

/** Distinguish project fields, shared fields and built-ins. A scope can itself have two fields with the same name. */
export function namedFields(fields: TReference[]): TReference[] {
  const names = new Set<string>();
  const duplicates = new Set<string>();
  for (const field of fields) {
    const key = fold(field.name);
    if (names.has(key)) duplicates.add(key);
    names.add(key);
  }
  return fields.map((field) => {
    if (!duplicates.has(fold(field.name))) return field;
    const scoped = `${field.name} (${field.scope})`;
    let name = scoped;
    let suffix = 2;
    while (names.has(fold(name))) name = `${scoped} ${suffix++}`;
    names.add(fold(name));
    return { ...field, name };
  });
}

export const inBraces = (name: string) => `{${name.replaceAll("}", "}}")}}`;

type TToken = { kind: "field" | "text"; start: number; end: number; closed: boolean };

// Quotes and escaped quotes follow the server's tokenizer. Braces inside a string are literal.
export function* tokens(text: string): Generator<TToken> {
  const quotes = '"“”„';
  for (let i = 0; i < text.length; ) {
    const start = i;
    const first = text[i++];
    if (first !== "{" && !quotes.includes(first)) continue;
    const field = first === "{";
    const escape = field ? "}" : '"';
    let closed = false;
    while (i < text.length) {
      if (field && text[i] === "\n") break;
      const next = text[i++];
      if (next === escape && text[i] === escape) i++;
      else if (field ? next === "}" : quotes.includes(next)) {
        closed = true;
        break;
      }
    }
    yield { kind: field ? "field" : "text", start, end: i, closed };
  }
}

function convert(text: string, replace: (name: string) => string | undefined) {
  let source = "";
  let cursor = 0;
  // Python counts Unicode code points. The textarea selection uses UTF-16 offsets in the visible expression.
  const offsets = [0];
  function copy(end: number) {
    const part = text.slice(cursor, end);
    source += part;
    for (const char of part) {
      cursor += char.length;
      offsets.push(cursor);
    }
  }
  for (const { start, end, kind, closed } of tokens(text)) {
    if (kind !== "field" || !closed) continue;
    const next = replace(text.slice(start + 1, end - 1).replaceAll("}}", "}"));
    if (!next) continue;
    copy(start);
    source += next;
    for (let i = 1, length = Array.from(next).length; i < length; i++) offsets.push(start);
    offsets.push(end);
    cursor = end;
  }
  copy(text.length);
  const selection = ({ from, to }: { from: number; to: number }) =>
    [offsets[from] ?? text.length, offsets[to] ?? text.length] as const;
  return { source, selection };
}

export function toNames(source: string, fields: TReference[]): string {
  const names = new Map(namedFields(fields).map(({ id, name }) => [`#${id}`, inBraces(name)]));
  return convert(source, (key) => names.get(key)).source;
}

/** Leave unresolved references intact. The checker knows both languages and reports unknown or ambiguous names. */
export function encode(text: string, fields: TReference[]) {
  const ids = new Map(namedFields(fields).map(({ id, name }) => [fold(name), `{#${id}}`]));
  return convert(text, (name) => ids.get(fold(name)));
}

export const toIds = (text: string, fields: TReference[]) => encode(text, fields).source;
