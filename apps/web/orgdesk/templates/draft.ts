// SPDX-License-Identifier: AGPL-3.0-only

import type { TPayload, TTemplateKind, TVariable, TVariableType } from "@/orgdesk/services/template.service";

/** A work item of a template (design 11.14, "Payload"). What the editor does not show yet is kept as it was. */
export type TItem = {
  n: number;
  parent?: number | null;
  title: string;
  priority?: string | { var: string };
  start?: string | null;
  due?: string | null;
  [key: string]: unknown;
};
export type TRow = { item: TItem; depth: number };

const KEY = /^[a-z][a-z0-9_]{0,29}$/;
const IN_TEXT = /\{\{\s*([^{}]*?)\s*\}\}/g;
export const PRIORITIES = ["none", "urgent", "high", "medium", "low"] as const;

export const isKey = (key: string) => KEY.test(key);

export const emptyDraft = (kind: TTemplateKind): TPayload => ({
  format: 1,
  kind,
  variables: [],
  items: [],
  links: [],
  cycles: [],
  modules: [],
  project: null,
});

export const itemsOf = (doc: TPayload): TItem[] => (doc.items ?? []) as TItem[];

/** The work items in the order of the outline: each after its parent, sub-items in the order they were added. */
export function outline(items: TItem[]): TRow[] {
  const numbers = new Set(items.map(({ n }) => n));
  const children = new Map<number | null, TItem[]>();
  for (const item of items) {
    const parent = item.parent != null && numbers.has(item.parent) ? item.parent : null;
    children.set(parent, [...(children.get(parent) ?? []), item]);
  }
  const rows: TRow[] = [];
  const seen = new Set<number>();
  const walk = (parent: number | null, depth: number) => {
    for (const item of children.get(parent) ?? []) {
      if (seen.has(item.n)) continue;
      seen.add(item.n);
      rows.push({ item, depth });
      walk(item.n, depth + 1);
    }
  };
  walk(null, 0);
  // Items whose parents go round are still shown, at the top level, so that they can be corrected.
  for (const item of items) if (!seen.has(item.n)) rows.push({ item, depth: 0 });
  return rows;
}

export const nextNumber = (rows: { n: number }[]) => rows.reduce((most, { n }) => Math.max(most, n), 0) + 1;

/** A value of `undefined`, `null` or `""` takes the key away. */
function withChange<T extends Record<string, unknown>>(row: T, change: Partial<T>): T {
  const next: Record<string, unknown> = { ...row };
  for (const [key, value] of Object.entries(change)) {
    if (value === undefined || value === null || value === "") delete next[key];
    else next[key] = value;
  }
  return next as T;
}

const withItems = (doc: TPayload, items: TItem[]): TPayload => ({ ...doc, items });

export function addItem(doc: TPayload, parent: number | null): { doc: TPayload; n: number } {
  const items = itemsOf(doc);
  const n = nextNumber(items);
  const item: TItem = parent === null ? { n, title: "" } : { n, parent, title: "" };
  return { doc: withItems(doc, [...items, item]), n };
}

export const changeItem = (doc: TPayload, n: number, change: Partial<TItem>): TPayload =>
  withItems(
    doc,
    itemsOf(doc).map((item) => (item.n === n ? withChange(item, change) : item))
  );

/** The work item and its sub-items, at every level. */
export function subtree(items: TItem[], n: number): Set<number> {
  const found = new Set([n]);
  let grew = true;
  while (grew) {
    grew = false;
    for (const item of items)
      if (item.parent != null && found.has(item.parent) && !found.has(item.n)) {
        found.add(item.n);
        grew = true;
      }
  }
  return found;
}

/** With its sub-items and the dependencies between them and the rest. */
export function removeItem(doc: TPayload, n: number): TPayload {
  const gone = subtree(itemsOf(doc), n);
  const links = (doc.links ?? []) as { from?: number; to?: number }[];
  return {
    ...withItems(
      doc,
      itemsOf(doc).filter((item) => !gone.has(item.n))
    ),
    links: links.filter((link) => !gone.has(link.from ?? -1) && !gone.has(link.to ?? -1)),
  };
}

const siblingsOf = (items: TItem[], item: TItem) => {
  const numbers = new Set(items.map(({ n }) => n));
  const parentOf = (one: TItem) => (one.parent != null && numbers.has(one.parent) ? one.parent : null);
  return items.filter((one) => parentOf(one) === parentOf(item));
};

/** Under the work item above it on the same level, as its last sub-item. */
export function indent(doc: TPayload, n: number): TPayload {
  const items = itemsOf(doc);
  const item = items.find((one) => one.n === n);
  if (!item) return doc;
  const siblings = siblingsOf(items, item);
  const above = siblings[siblings.indexOf(item) - 1];
  return above ? changeItem(doc, n, { parent: above.n }) : doc;
}

/** Beside its parent, after it. */
export function outdent(doc: TPayload, n: number): TPayload {
  const items = itemsOf(doc);
  const item = items.find((one) => one.n === n);
  const parent = item && items.find((one) => one.n === item.parent);
  if (!item || !parent) return doc;
  // `null` takes the parent away, so that the item is at the top.
  return changeItem(doc, n, { parent: parent.parent ?? null });
}

/** One place up or down among the work items of the same level, with its sub-items. */
export function move(doc: TPayload, n: number, by: -1 | 1): TPayload {
  const items = itemsOf(doc);
  const item = items.find((one) => one.n === n);
  if (!item) return doc;
  const siblings = siblingsOf(items, item);
  const other = siblings[siblings.indexOf(item) + by];
  if (!other) return doc;
  const next = [...items];
  const [here, there] = [items.indexOf(item), items.indexOf(other)];
  next[here] = other;
  next[there] = item;
  return withItems(doc, next);
}

// Variables

export function keyFor(name: string, taken: Iterable<string>): string {
  const used = new Set(taken);
  let base = name
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 26);
  if (!base) base = "value";
  if (!/^[a-z]/.test(base)) base = `v_${base}`.slice(0, 26);
  if (!used.has(base)) return base;
  for (let count = 2; ; count += 1) if (!used.has(`${base}_${count}`)) return `${base}_${count}`;
}

export function addVariable(doc: TPayload, type: TVariableType): { doc: TPayload; key: string } {
  const key = keyFor(
    "value",
    doc.variables.map((one) => one.key)
  );
  const variable: TVariable = { key, type, name: { en: "", ar: "" } };
  if (type === "choice") variable.options = [];
  if (type === "money") variable.currency = "SAR";
  return { doc: { ...doc, variables: [...doc.variables, variable] }, key };
}

export const changeVariable = (doc: TPayload, key: string, change: Partial<TVariable>): TPayload => ({
  ...doc,
  variables: doc.variables.map((one) => (one.key === key ? withChange(one, change) : one)),
});

export const removeVariable = (doc: TPayload, key: string): TPayload => ({
  ...doc,
  variables: doc.variables.filter((one) => one.key !== key),
});

export function moveVariable(doc: TPayload, key: string, by: -1 | 1): TPayload {
  const variables = [...doc.variables];
  const here = variables.findIndex((one) => one.key === key);
  const there = here + by;
  if (here < 0 || there < 0 || there >= variables.length) return doc;
  [variables[here], variables[there]] = [variables[there], variables[here]];
  return { ...doc, variables };
}

/** Whether a text, a rule or a value names the variable: `{{key}}` in a text or a rule, `{var: key}` elsewhere. */
function names(value: unknown, key: string): boolean {
  if (typeof value === "string") {
    for (const [, inside] of value.matchAll(IN_TEXT)) if (inside.split(/[\s.|]/)[0] === key) return true;
    return false;
  }
  if (Array.isArray(value)) return value.some((one) => names(one, key));
  if (value && typeof value === "object") {
    const row = value as Record<string, unknown>;
    if (row.var === key) return true;
    return Object.values(row).some((one) => names(one, key));
  }
  return false;
}

export type TUse = { kind: "item"; n: number } | { kind: "variable"; key: string } | { kind: "other"; part: string };

/** Where a variable is used, so that one in use is not deleted and its key not changed. */
export function usesOf(doc: TPayload, key: string): TUse[] {
  const uses: TUse[] = [];
  for (const item of itemsOf(doc)) if (names(item, key)) uses.push({ kind: "item", n: item.n });
  for (const one of doc.variables)
    if (one.key !== key && names(one.default, key)) uses.push({ kind: "variable", key: one.key });
  for (const part of ["cycles", "modules", "project"] as const)
    if (names(doc[part], key)) uses.push({ kind: "other", part });
  return uses;
}

/** A new key in every place that names the old one. Only for a key that is not used, until renaming is offered. */
export const renameKey = (doc: TPayload, key: string, next: string): TPayload => ({
  ...doc,
  variables: doc.variables.map((one) => (one.key === key ? { ...one, key: next } : one)),
});

// Problems

export type TProblem = { at: string; code: string; message: string };
export type TProblemsBy = { items: Map<number, string[]>; variables: Map<string, string[]>; other: string[] };

const add = <K>(map: Map<K, string[]>, key: K, message: string) => map.set(key, [...(map.get(key) ?? []), message]);

/** The problems of publishing, at the work item or variable they are about: `items.3.title` is the fourth item. */
export function problemsBy(doc: TPayload, problems: TProblem[]): TProblemsBy {
  const found: TProblemsBy = { items: new Map(), variables: new Map(), other: [] };
  const items = itemsOf(doc);
  for (const { at, message } of problems) {
    const [list, index] = at.split(".");
    const item = list === "items" ? items[Number(index)] : undefined;
    const variable = list === "variables" ? doc.variables[Number(index)] : undefined;
    if (item) add(found.items, item.n, message);
    else if (variable) add(found.variables, variable.key, message);
    else found.other.push(message);
  }
  return found;
}
