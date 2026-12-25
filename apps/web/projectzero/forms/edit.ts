// SPDX-License-Identifier: AGPL-3.0-only

import { pick } from "lodash-es";
import type { TCondition, TDefinition, TItem, TItemType, TOp, TOption, TRule } from "./types";

/* Every change that the editor makes to the questions, as plain functions. */

export const MOST_ITEMS = 200;

/** A copy of the list with `fresh` in the place of `count` entries. */
export const splice = <T>(list: T[], at: number, count: number, ...fresh: T[]) => [
  ...list.slice(0, at),
  ...fresh,
  ...list.slice(at + count),
];

/** The types as they are offered. */
export const GROUPS: { key: string; types: TItemType[] }[] = [
  { key: "choose", types: ["choice", "choices", "dropdown", "yes_no"] },
  { key: "write", types: ["short_text", "long_text", "number", "email", "phone", "link"] },
  { key: "rate", types: ["stars", "scale", "ranking", "table"] },
  { key: "more", types: ["date", "time", "file", "person", "section"] },
];

const LETTERS = "abcdefghijklmnopqrstuvwxyz";
/** It begins with a letter, as the server wants it. */
export const newId = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(10)), (byte) => LETTERS[byte % LETTERS.length]).join("");

export const newOption = (label = ""): TOption => ({ id: newId(), label });
const options = (count: number) => Array.from({ length: count }, () => newOption());

/** What a type has beside its title, with what it starts with. */
const OWN: Record<TItemType, () => Partial<TItem>> = {
  short_text: () => ({ shortest: null, longest: null, pattern: null, right: null, points: 1 }),
  long_text: () => ({ shortest: null, longest: null }),
  choice: () => ({ options: options(2), other: false, right: null, points: 1 }),
  dropdown: () => ({ options: options(2), other: false, right: null, points: 1 }),
  choices: () => ({ options: options(2), other: false, low: null, high: null, right: null, points: 1 }),
  yes_no: () => ({ right: null, points: 1 }),
  number: () => ({ low: null, high: null, whole: false, right: null, points: 1 }),
  date: () => ({ low: null, high: null }),
  time: () => ({}),
  scale: () => ({ low: 1, high: 5, low_label: "", high_label: "" }),
  stars: () => ({ high: 5 }),
  ranking: () => ({ options: options(3) }),
  table: () => ({ rows: options(2), columns: options(3), several: false }),
  email: () => ({}),
  phone: () => ({}),
  link: () => ({}),
  file: () => ({ most: 1, kinds: "any" }),
  person: () => ({}),
  section: () => ({ picture: null }),
};

const COMMON = ["id", "title", "help", "show_if"] as const;

export function newItem(type: TItemType): TItem {
  const item: TItem = { id: newId(), type, title: "", help: "", show_if: null, ...OWN[type]() };
  return type === "section" ? item : { ...item, required: false, end_if: null };
}

/** Settings that a type had before, so that a look at another type loses nothing. */
export type TMemory = Partial<Record<TItemType, TItem>>;

/** The same question with another way to answer it. Its texts, its options and its rules stay. */
export function changeType(item: TItem, type: TItemType, memory: TMemory = {}): TItem {
  if (item.type === type) return item;
  const fresh = newItem(type);
  const own = Object.keys(OWN[type]()) as (keyof TItem)[];
  const next: TItem = { ...fresh, ...pick(memory[type] ?? {}, own), ...pick(item, COMMON) };
  if (type !== "section") {
    const before = item.type === "section" ? memory[type] : item;
    next.required = before?.required ?? false;
    next.end_if = before?.end_if ?? null;
  }
  // A list that somebody wrote is a list in every type that has one.
  const list = item.options ?? item.rows ?? lastList(memory);
  if (list?.some(({ label }) => label)) {
    if ("options" in next) next.options = list.slice(0, type === "ranking" ? 20 : 200);
    if ("rows" in next) next.rows = list.slice(0, 50);
  }
  if (next.options && "right" in next) {
    const right = item.options ? item.right : next.right;
    next.right = Array.isArray(right) ? right.filter((id) => next.options?.some((option) => option.id === id)) : null;
  }
  if (next.points !== undefined) next.points = item.points ?? next.points;
  return next;
}

const lastList = (memory: TMemory) => {
  const known = Object.values(memory).find((item) => (item.options ?? item.rows)?.some(({ label }) => label));
  return known?.options ?? known?.rows;
};

export const insertAfter = (items: TItem[], after: string | null, item: TItem): TItem[] => {
  const at = items.findIndex(({ id }) => id === after);
  return splice(items, at < 0 ? items.length : at + 1, 0, item);
};

export function moveItem<T>(items: T[], from: number, to: number): T[] {
  if (to < 0 || to >= items.length || from === to) return items;
  return splice(splice(items, from, 1), to, 0, items[from]);
}

const without = (rule: TRule | null | undefined, id: string): TRule | null => {
  if (!rule?.conditions.some(({ question }) => question === id)) return rule ?? null;
  const conditions = rule.conditions.filter(({ question }) => question !== id);
  return conditions.length ? { ...rule, conditions } : null;
};

/** Takes a question away, and what the rules of others ask about it. */
const LISTS = { options: 2, rows: 1, columns: 2 };

/** Leaves out the lines nobody wrote anything in, as long as enough are left and no rule asks about them. */
export function withoutEmpty(definition: TDefinition): TDefinition {
  const all = JSON.stringify(definition.items);
  const isUsed = (id: string) => all.split(`"${id}"`).length > 2;
  let isChanged = false;
  const items = definition.items.map((item) => {
    const change: Partial<TItem> = {};
    for (const [key, least] of Object.entries(LISTS) as [keyof typeof LISTS, number][]) {
      const list = item[key];
      const kept = list?.filter(({ id, label }) => label.trim() || isUsed(id));
      if (list && kept && kept.length < list.length && kept.length >= least) change[key] = kept;
    }
    if (!Object.keys(change).length) return item;
    isChanged = true;
    return { ...item, ...change };
  });
  return isChanged ? { ...definition, items } : definition;
}

export const removeItem = (items: TItem[], id: string): TItem[] =>
  items
    .filter((item) => item.id !== id)
    // oxlint-disable-next-line oxc/no-map-spread -- the items before have to stay as they were, for undo
    .map((item) => {
      const show_if = without(item.show_if, id);
      const end_if = without(item.end_if, id);
      return show_if === item.show_if && end_if === (item.end_if ?? null)
        ? item
        : { ...item, show_if, ...("end_if" in item && { end_if }) };
    });

export function copyItem(item: TItem): TItem {
  const id = newId();
  const renamed = (condition: TCondition) =>
    condition.question === item.id ? { ...condition, question: id } : condition;
  return {
    ...item,
    id,
    ...(item.end_if && { end_if: { ...item.end_if, conditions: item.end_if.conditions.map(renamed) } }),
  };
}

const CHOICE_OPS: TOp[] = ["is", "is_not", "answered", "empty"];
const RANGE_OPS: TOp[] = ["is", "is_not", "at_least", "at_most", "answered", "empty"];
const TEXT_OPS: TOp[] = ["is", "is_not", "contains", "answered", "empty"];

/** What a rule can ask about the answer to such a question. */
export function opsOf(type: TItemType): TOp[] {
  switch (type) {
    case "choice":
    case "choices":
    case "dropdown":
    case "yes_no":
      return CHOICE_OPS;
    case "number":
    case "scale":
    case "stars":
    case "date":
    case "time":
      return RANGE_OPS;
    case "short_text":
    case "long_text":
    case "email":
    case "phone":
    case "link":
      return TEXT_OPS;
    default:
      return ["answered", "empty"];
  }
}

/** A condition about this question that is as good as any to begin with. */
export function newCondition(item: TItem): TCondition {
  const [op] = opsOf(item.type);
  const value =
    op === "answered"
      ? null
      : item.options
        ? item.options.slice(0, 1).map(({ id }) => id)
        : item.type === "yes_no"
          ? true
          : item.type === "number" || item.type === "scale" || item.type === "stars"
            ? Number(item.high ?? 1)
            : "";
  return { question: item.id, op, value };
}

/** Pasted lines become options, one each. */
export function pasteOptions(list: TOption[], at: number, text: string, most: number): TOption[] | null {
  const lines = text.split(/\r?\n/).flatMap((line) => line.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, "").trim() || []);
  if (lines.length < 2) return null;
  const [first, ...rest] = lines;
  const here = { ...list[at], label: list[at].label || first };
  const more = list[at].label ? lines : rest;
  return splice(list, at, 1, here, ...more.map((line) => newOption(line.slice(0, 500)))).slice(0, most);
}
