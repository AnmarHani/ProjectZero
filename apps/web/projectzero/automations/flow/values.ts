// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

// The small language of `{{ path | filter: argument }}`, as far as a screen needs it. The server has the last word.

import type { Graph, Kind, Step } from "../model";
import {
  backwards,
  before,
  EACH,
  ERROR,
  inOrder,
  linesFrom,
  loopsAround,
  reach,
  stepOf,
  valueOf,
  type Kinds,
} from "./graph";

/** People that a step names by their part in it. The server looks up who that is when the step runs. */
export const ROLES = ["assignees", "creator", "starter"] as const;
export const isRole = (entry: unknown): entry is (typeof ROLES)[number] =>
  (ROLES as readonly unknown[]).includes(entry);

export type Path = (string | number)[];
export type Value = { type: "value"; raw: string; path: Path | null; filters: string; broken: boolean };
export type Part = { type: "text"; text: string } | Value;

const NAME = /[\w-]+/y;
const INDEX = /\[\s*(\d{1,6})\s*\]/y;
const KEY = /\[\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*\]/y;
const QUOTED = /"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'/y;
const FILTERS =
  /(?:\s*\|\s*[\w-]+\s*(?::\s*(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[-\w.]+)(?:\s*,\s*(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[-\w.]+))*)?)*\s*/y;

const at = (pattern: RegExp, text: string, from: number) => {
  pattern.lastIndex = from;
  return pattern.exec(text);
};
const unquoted = (text: string) => text.slice(1, -1).replace(/\\(.)/g, "$1");

/** What stands between `{{` and `}}`. A path of null: it begins with a text in quotes. */
function read(raw: string): Omit<Value, "type" | "raw"> {
  const broken = { path: null, filters: "", broken: true };
  const inside = raw.slice(2, -2);
  let i = inside.length - inside.trimStart().length;
  let path: Path | null = null;
  const quoted = at(QUOTED, inside, i);
  if (quoted) i += quoted[0].length;
  else {
    const first = at(NAME, inside, i);
    if (!first) return broken;
    path = [first[0]];
    i += first[0].length;
    for (;;) {
      const index = at(INDEX, inside, i);
      const key = index ? null : at(KEY, inside, i);
      const name = index || key || inside[i] !== "." ? null : at(NAME, inside, i + 1);
      if (index) path.push(Number(index[1]));
      else if (key) path.push(unquoted(key[1]));
      else if (name) path.push(name[0]);
      else break;
      i += (index ?? key)?.[0].length ?? name![0].length + 1;
    }
  }
  const filters = at(FILTERS, inside, i)?.[0] ?? "";
  if (i + filters.length !== inside.length) return broken;
  return { path, filters: filters.trim(), broken: false };
}

/** The end of an expression, which may hold `}}` in quotes. */
function endOf(text: string, start: number) {
  for (let i = start + 2; i < text.length; ) {
    const quoted = at(QUOTED, text, i);
    if (quoted) i += quoted[0].length;
    else if (text.startsWith("}}", i)) return i + 2;
    else i++;
  }
  return -1;
}

export function partsOf(text: string): Part[] {
  const found: Part[] = [];
  let i = 0;
  while (i < text.length) {
    const start = text.indexOf("{{", i);
    const end = start < 0 ? -1 : endOf(text, start);
    if (end < 0) {
      found.push({ type: "text", text: text.slice(i) });
      break;
    }
    if (start > i) found.push({ type: "text", text: text.slice(i, start) });
    const raw = text.slice(start, end);
    found.push({ type: "value", raw, ...read(raw) });
    i = end;
  }
  return found;
}

export const hasValue = (value: unknown): value is string => typeof value === "string" && value.includes("{{");
/** The one inserted value that a setting consists of, or null when there is text beside it. */
export function onlyValue(value: unknown): Value | null {
  if (!hasValue(value)) return null;
  const parts = partsOf(value.trim());
  return parts.length === 1 && parts[0].type === "value" ? parts[0] : null;
}

const PLAIN = /^[\w-]+$/;
export const pathText = (path: Path) =>
  path
    .map((part, i) => {
      if (typeof part === "number") return `[${part}]`;
      if (i === 0) return part;
      return PLAIN.test(part) ? `.${part}` : `[${JSON.stringify(part)}]`;
    })
    .join("");
export const expression = (path: Path, filters = "") => `{{ ${pathText(path)}${filters ? ` ${filters}` : ""} }}`;

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

/** What a path leads to. A name on a list gives that part of each of its entries. */
export function follow(value: unknown, path: Path): unknown {
  return path.reduce<unknown>((found, part) => {
    if (typeof part === "number") return Array.isArray(found) ? found[part] : undefined;
    if (isObject(found)) return Object.hasOwn(found, part) ? found[part] : undefined;
    if (Array.isArray(found))
      return found.flatMap((each) =>
        isObject(each) && each[part] !== undefined && each[part] !== null ? [each[part]] : []
      );
    return undefined;
  }, value);
}

/** A value in a few words, for the picker. */
export function shortly(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (Array.isArray(value)) return value.map(shortly).filter(Boolean).join(", ");
  if (isObject(value)) return shortly(value.name ?? value.title ?? value.code ?? "");
  return String(value);
}

/** What stands before a step and can be used in it: the nearest first. `data` is of the last test or an example. */
export type Source = { key: string; step: Step | null; path: Path; data: unknown; isSample: boolean };
export type Outputs = Map<string, unknown>;

/** What a step will give when it was not tested yet. */
export function sampleOf(step: Step, kind: Kind | undefined): unknown {
  if (step.kind === "manual") {
    const inputs = kind && valueOf(step, { key: "inputs", default: null });
    const usual: Record<string, unknown> = { number: 1, switch: true, date: new Date().toISOString().slice(0, 10) };
    const rows = Array.isArray(inputs) ? (inputs as { key: string; label?: string; type?: string }[]) : [];
    return {
      ...kind?.sample,
      inputs: Object.fromEntries(rows.map((row) => [row.key, usual[row.type ?? ""] ?? row.label ?? row.key])),
    };
  }
  if (step.kind === "set_values") {
    const rows = Array.isArray(step.params.rows) ? (step.params.rows as { name?: string; value?: unknown }[]) : [];
    return Object.fromEntries(rows.flatMap(({ name, value }) => (name?.trim() ? [[name.trim(), value ?? ""]] : [])));
  }
  const chosen = kind?.fields.flatMap(({ key, options }) => options.filter(({ value }) => value === step.params[key]));
  return Object.assign({}, kind?.sample, ...(chosen ?? []).map(({ sample }) => sample));
}

/** What a step gives to those that only its way out for failures leads to. */
const failureOf = (step: Step, kind: Kind | undefined) => {
  const isAnswer = !!kind?.ports.some(({ key }) => key === ERROR);
  return { ...(isAnswer && { ...(sampleOf(step, kind) as object), status: 404 }), message: "…" };
};
function isAfterFailure(graph: Graph, from: string, id: string) {
  const leads = linesFrom(graph, from).filter(({ to }) => to === id || reach(graph, to).has(id));
  return leads.length > 0 && leads.every(({ port }) => port === ERROR);
}

export function sourcesFor(graph: Graph, kinds: Kinds, id: string, outputs: Outputs): Source[] {
  const earlier = before(graph, id);
  const loops = loopsAround(graph, kinds, id);
  const steps = inOrder(graph, kinds).filter((step) => earlier.has(step.id));
  const sourceAt = (step: Step, path: Path): Source => {
    const [output, kind, hasFailed] = [outputs.get(step.id), kinds.get(step.kind), isAfterFailure(graph, step.id, id)];
    // An answer from a time when all went well says nothing about a failure, and the other way round.
    const isReal = isObject(output) && !output._cut && (!hasFailed || "message" in output);
    const data = isReal ? output : hasFailed ? failureOf(step, kind) : sampleOf(step, kind);
    return { key: step.id, step, path, data, isSample: !isReal };
  };
  const isTrigger = (step: Step) => !!kinds.get(step.kind)?.trigger;

  /** One entry of the list that the innermost "For each" goes through. */
  const turn = (): Source[] => {
    const loop = stepOf(graph, loops.at(-1));
    if (!loop) return [];
    const list = onlyValue(loop.params.list);
    const step = list?.path?.[0] === "steps" ? stepOf(graph, String(list.path[1])) : undefined;
    const rest = list?.path?.slice(step ? 2 : 1) ?? [];
    const start = steps.find(isTrigger);
    const from = step
      ? sourceAt(step, []).data
      : list?.path?.[0] === "trigger" && start
        ? sourceAt(start, []).data
        : undefined;
    const items = follow(from, rest);
    const item = Array.isArray(items) ? items[0] : undefined;
    return [
      { key: "loop", step: loop, path: ["loop"], data: { item: item ?? "", number: 1, count: 2 }, isSample: true },
    ];
  };
  const triggers = steps.filter(isTrigger);
  const own = backwards(steps.filter((step) => !isTrigger(step) && !loops.includes(step.id)))
    .map((step) => sourceAt(step, ["steps", step.id]))
    .filter(({ data }) => isObject(data) && Object.keys(data).length > 0);
  // With several triggers one may have run and the others not. What all of them give comes from the first with data.
  const starts = triggers.map((step) => sourceAt(step, ["trigger"]));
  return [...turn(), ...starts, ...own];
}

export type Entry = { path: Path; value: unknown; depth: number; isOpenable: boolean };
const HIDDEN = new Set(["id", "_preview", "_cut"]);
const MOST = 60;

/** The parts of some data that a person can choose, one row each. IDs are left to those who type. */
export function entriesOf(data: unknown, path: Path, depth = 0): Entry[] {
  if (!isObject(data)) return [];
  const rows = Object.entries(data).filter(([key]) => !HIDDEN.has(key));
  return rows.slice(0, MOST).map(([key, value]) => {
    const inner = Array.isArray(value) ? value.find(isObject) : value;
    return { path: [...path, key], value, depth, isOpenable: isObject(inner) && Object.keys(inner).length > 0 };
  });
}

/** What an entry holds inside. A list shows the parts of its first entry, which stand for those of all. */
export const insideOf = ({ value, path, depth }: Entry) =>
  entriesOf(Array.isArray(value) ? value.find(isObject) : value, path, depth + 1);

/** The step whose data an inserted value reads, for its chip. */
export function sourceOf(graph: Graph, kinds: Kinds, id: string, path: Path) {
  if (path[0] === "steps") return { step: stepOf(graph, String(path[1])), rest: path.slice(2) };
  if (path[0] === "loop") return { step: stepOf(graph, loopsAround(graph, kinds, id).at(-1)), rest: path.slice(1) };
  if (path[0] === "trigger")
    return { step: graph.nodes.find((step) => kinds.get(step.kind)?.trigger), rest: path.slice(1) };
  return { step: undefined, rest: path };
}

/** The steps that a list can be taken from come with a "For each" that starts right away. */
export const isLoop = (kind: Kind | undefined) => !!kind?.ports.some(({ key }) => key === EACH);
