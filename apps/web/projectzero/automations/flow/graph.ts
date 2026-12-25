// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

// Every change of a flow as a function from one graph to the next. Nothing here draws or saves.

import { sortBy } from "lodash-es";
import type { Field, Graph, Kind, Line, Params, Port, Step } from "../model";

export const NEXT = "next";
export const EACH = "each";
export const ERROR = "error";
/** From one step to the next one beside it, as the server places them. */
export const STEP_X = 280;
export const STEP_Y = 140;
const LANE_GAP = 40;

export type Kinds = Map<string, Kind>;
/** Where a new step goes: after a way out of a step, on a line, or anywhere. */
export type Spot = { after?: { id: string; port: string }; line?: Line; at?: { x: number; y: number } };

export const isSameLine = (one: Line, other: Line) =>
  one.from === other.from && one.port === other.port && one.to === other.to;
/** The rows from the last to the first. */
export const backwards = <T>(rows: T[]) => rows.map((_, i) => rows[rows.length - 1 - i]);
export const lineKey = ({ from, port, to }: Line) => `${from}:${port}:${to}`;
export const stepOf = (graph: Graph, id: string | null | undefined) => graph.nodes.find((node) => node.id === id);
export const linesFrom = (graph: Graph, id: string, port?: string) =>
  graph.edges.filter((line) => line.from === id && (port === undefined || line.port === port));
export const linesTo = (graph: Graph, id: string) => graph.edges.filter((line) => line.to === id);

const highest = (graph: Graph) => Math.max(0, ...graph.nodes.map(({ id }) => Number(id.slice(1)) || 0));

/** An ID that no step of the graphs has or had. IDs are never used twice, because runs and texts point at them. */
export const freshId = (...graphs: Graph[]) => `n${Math.max(0, ...graphs.map(highest)) + 1}`;

/** Whether a setting counts, by the values of the others. The server asks the same. */
export function isShown(field: Field, params: Params, fields: Field[]): boolean {
  return Object.entries(field.shown_if ?? {}).every(([key, wanted]) => {
    const value = params[key] ?? fields.find((each) => each.key === key)?.default;
    return Array.isArray(wanted) ? wanted.includes(value) : value === wanted;
  });
}

export const valueOf = (step: Step, field: Pick<Field, "key" | "default">) =>
  step.params[field.key] === undefined ? field.default : step.params[field.key];

type Case = { key: string; is?: unknown };
export const casesOf = (step: Step, kind: Kind | undefined): Case[] => {
  const cases = kind?.ports_from ? step.params[kind.ports_from] : null;
  return Array.isArray(cases) ? cases.filter((each): each is Case => typeof each?.key === "string") : [];
};

/** Whether every step of this kind has a way out for when it fails, without anybody asking for one. */
export const alwaysFails = (kind: Kind) => kind.ports.some(({ key }) => key === ERROR);

/** The ways out of this very step, from top to bottom. `label` of a case is what it compares with. */
export function portsOf(
  step: Step,
  kind: Kind | undefined,
  words: { error: string; empty: string; case?: (is: string) => string }
): Port[] {
  if (!kind) return [];
  const own = casesOf(step, kind).map(({ key, is }) => ({
    key,
    label: is === undefined || is === null || is === "" ? words.empty : (words.case ?? String)(String(is)),
  }));
  const isExtra = step.on_error === "path" && !kind.trigger && !alwaysFails(kind);
  const error = isExtra ? [{ key: ERROR, label: words.error }] : [];
  return [...own, ...kind.ports, ...error];
}

/** Everything that comes after these steps, without them. */
export function reach(graph: Graph, ...ids: string[]) {
  const found = new Set<string>();
  const waiting = [...ids];
  while (waiting.length) {
    for (const { to } of linesFrom(graph, waiting.pop()!)) {
      if (found.has(to)) continue;
      found.add(to);
      waiting.push(to);
    }
  }
  return found;
}

/** Everything that comes before a step, without it. */
export function before(graph: Graph, id: string) {
  const found = new Set<string>();
  const waiting = [id];
  while (waiting.length) {
    for (const { from } of linesTo(graph, waiting.pop()!)) {
      if (found.has(from)) continue;
      found.add(from);
      waiting.push(from);
    }
  }
  return found;
}

/** The steps that a "For each" repeats. */
export const bodyOf = (graph: Graph, loop: string) => {
  const first = linesFrom(graph, loop, EACH).map(({ to }) => to);
  return new Set([...first, ...reach(graph, ...first)]);
};

/** The loops that a step stands in, from the outside to the inside. */
export function loopsAround(graph: Graph, kinds: Kinds, id: string) {
  const loops = [...before(graph, id)].filter(
    (each) =>
      kinds.get(stepOf(graph, each)?.kind ?? "")?.ports.some(({ key }) => key === EACH) && bodyOf(graph, each).has(id)
  );
  const depth = (loop: string) => loops.filter((other) => bodyOf(graph, other).has(loop)).length;
  return sortBy(loops, depth);
}

/** The steps in the order in which they run, from left to right. What nothing leads to comes last. */
export function inOrder(graph: Graph, kinds: Kinds): Step[] {
  const sorted = sortBy(graph.nodes, ["x", "y"]);
  const place = new Map(sorted.map((step, i) => [step.id, i]));
  const next = (id: string) =>
    sortBy([...new Set(linesFrom(graph, id).map(({ to }) => to))], (each) => place.get(each) ?? 0);
  const found = new Set<string>();
  const follow = (waiting: string[]) => {
    while (waiting.length) {
      const id = waiting.shift()!;
      if (found.has(id)) continue;
      found.add(id);
      waiting.push(...next(id));
    }
  };
  follow(sorted.filter(({ kind }) => kinds.get(kind)?.trigger).map(({ id }) => id));
  for (const { id } of sorted) if (!found.has(id) && !linesTo(graph, id).length) follow([id]);
  for (const { id } of sorted) follow([id]);
  return [...found].map((id) => stepOf(graph, id)!);
}

/** Whether a line may be drawn: not into a trigger, not back to where it came from, and not twice. */
export function mayConnect(graph: Graph, kinds: Kinds, line: Line) {
  const [from, to] = [stepOf(graph, line.from), stepOf(graph, line.to)];
  if (!from || !to || from === to || kinds.get(to.kind)?.trigger) return false;
  return !graph.edges.some((each) => isSameLine(each, line)) && !reach(graph, line.to).has(line.from);
}

export const connect = (graph: Graph, line: Line): Graph => ({ ...graph, edges: [...graph.edges, line] });
export const disconnect = (graph: Graph, ...lines: Line[]): Graph => ({
  ...graph,
  edges: graph.edges.filter((each) => !lines.some((line) => isSameLine(each, line))),
});

export const changeStep = (graph: Graph, id: string, change: Partial<Step>): Graph => ({
  ...graph,
  nodes: graph.nodes.map((step) => (step.id === id ? { ...step, ...change } : step)),
});

/** A change of the settings. A line from a way out that is gone with it goes as well. */
export function changeParams(graph: Graph, id: string, params: Params, kind: Kind | undefined): Graph {
  const changed = changeStep(graph, id, { params });
  if (!kind?.ports_from) return changed;
  const step = stepOf(changed, id)!;
  const ports = new Set(portsOf(step, kind, { error: "", empty: "" }).map(({ key }) => key));
  return { ...changed, edges: changed.edges.filter(({ from, port }) => from !== id || ports.has(port)) };
}

export const newStep = (id: string, kind: Kind, at: { x: number; y: number }): Step => ({
  id,
  kind: kind.kind,
  name: "",
  ...at,
  params: {},
  on_error: "stop",
  retry: { times: 0, seconds: 60 },
  off: false,
  note: "",
});

const isTaken = (graph: Graph, x: number, y: number) =>
  graph.nodes.some((step) => Math.abs(step.x - x) < STEP_X - 40 && Math.abs(step.y - y) < STEP_Y - 20);

function freeBelow(graph: Graph, x: number, y: number) {
  let free = y;
  while (isTaken(graph, x, free)) free += STEP_Y;
  return { x, y: free };
}

/** The first way on from a step: what follows when nothing special happens. */
export const mainPort = (kind: Kind | undefined, step: Step) =>
  (kind?.ports.some(({ key }) => key === NEXT) ? NEXT : (casesOf(step, kind)[0]?.key ?? kind?.ports[0]?.key)) ?? null;

/** The way out of a step that leads nowhere yet: the main one, or else the first. */
function openPort(graph: Graph, kinds: Kinds, step: Step) {
  const kind = kinds.get(step.kind);
  const isOpen = (key: string | null | undefined) => !!key && !linesFrom(graph, step.id, key).length;
  const main = mainPort(kind, step);
  if (isOpen(main)) return main;
  return portsOf(step, kind, { error: "", empty: "" }).find(({ key }) => isOpen(key))?.key ?? null;
}

/** Where a step goes that is to follow this one: on an open way out, or else between it and the next one. */
export function spotAfter(graph: Graph, kinds: Kinds, step: Step): Spot | null {
  const port = openPort(graph, kinds, step);
  if (port) return { after: { id: step.id, port } };
  const [line] = linesFrom(graph, step.id);
  return line ? { line } : null;
}

/** Adds a step and connects it. On a line it goes between the two, and what comes after makes room. */
export function addStep(graph: Graph, kinds: Kinds, kind: Kind, { after, line, at }: Spot, id: string): Graph {
  if (line) {
    const [from, to] = [stepOf(graph, line.from)!, stepOf(graph, line.to)!];
    const step = newStep(id, kind, { x: from.x + STEP_X, y: to.y });
    const lacks = from.x + 2 * STEP_X - to.x;
    const moved = lacks > 0 ? reach(graph, line.from) : new Set<string>();
    const nodes = graph.nodes.map((each) =>
      moved.has(each.id) && each.x >= to.x ? { ...each, x: each.x + lacks } : each
    );
    const made = { ...disconnect(graph, line), nodes: [...nodes, step] };
    const on = mainPort(kind, step);
    const edges = [{ from: line.from, port: line.port, to: id }, ...(on ? [{ from: id, port: on, to: line.to }] : [])];
    return { ...made, edges: [...made.edges, ...edges] };
  }
  if (after && !kind.trigger) {
    const from = stepOf(graph, after.id)!;
    const ports = portsOf(from, kinds.get(from.kind), { error: "", empty: "" });
    const row = Math.max(
      0,
      ports.findIndex(({ key }) => key === after.port)
    );
    const spot = at ?? freeBelow(graph, from.x + STEP_X, from.y + (ports.length > 1 ? row * STEP_Y : 0));
    const made = { ...graph, nodes: [...graph.nodes, newStep(id, kind, spot)] };
    return connect(made, { from: after.id, port: after.port, to: id });
  }
  if (kind.trigger && !at) {
    const other = graph.nodes.find((each) => kinds.get(each.kind)?.trigger);
    const first = other ?? sortBy(graph.nodes, ["x", "y"])[0];
    const x = other?.x ?? (first ? first.x - STEP_X : 0);
    const made = { ...graph, nodes: [...graph.nodes, newStep(id, kind, freeBelow(graph, x, first?.y ?? 0))] };
    // Another trigger starts the same steps. The first one of a flow that has steps already starts those.
    const goals = other
      ? linesFrom(graph, other.id).map(({ to }) => to)
      : graph.nodes.filter((each) => !linesTo(graph, each.id).length).map((each) => each.id);
    return goals.reduce((made_, to) => connect(made_, { from: id, port: NEXT, to }), made);
  }
  const last = graph.nodes.reduce((most, step) => Math.max(most, step.x + STEP_X), 0);
  return { ...graph, nodes: [...graph.nodes, newStep(id, kind, at ?? freeBelow(graph, last, 0))] };
}

/** The open way out where a step goes that was chosen without a place: after `from`, or at the end of the flow. */
export function openEnd(graph: Graph, kinds: Kinds, from?: string): Spot["after"] {
  const order = inOrder(graph, kinds);
  const chosen = stepOf(graph, from);
  for (const step of chosen ? [chosen] : backwards(order)) {
    const port = openPort(graph, kinds, step);
    if (port) return { id: step.id, port };
  }
  return chosen ? { id: chosen.id, port: mainPort(kinds.get(chosen.kind), chosen) ?? NEXT } : undefined;
}

/** Takes steps out. Where a plain step stood, its line closes again. */
export function removeSteps(graph: Graph, ids: string[]): Graph {
  let { nodes, edges } = graph;
  for (const id of ids) {
    const [into, out] = [edges.filter(({ to }) => to === id), edges.filter(({ from }) => from === id)];
    nodes = nodes.filter((step) => step.id !== id);
    edges = edges.filter(({ from, to }) => from !== id && to !== id);
    if (out.some(({ port }) => port !== NEXT)) continue;
    for (const { from, port } of into)
      for (const { to } of out) {
        const line = { from, port, to };
        if (!edges.some((each) => isSameLine(each, line))) edges = [...edges, line];
      }
  }
  return { nodes, edges };
}

/** The chosen steps with the lines between them. */
export const pick = (graph: Graph, ids: string[]): Graph => ({
  nodes: graph.nodes.filter(({ id }) => ids.includes(id)),
  edges: graph.edges.filter(({ from, to }) => ids.includes(from) && ids.includes(to)),
});

/** Texts name other steps by their ID. */
function renamed(value: unknown, names: Map<string, string>): unknown {
  if (typeof value === "string")
    return value.includes("{{")
      ? value.replace(/\bsteps\.(n\d+)\b/g, (all, id: string) => `steps.${names.get(id) ?? id}`)
      : value;
  if (Array.isArray(value)) return value.map((each) => renamed(each, names));
  if (value && typeof value === "object")
    return Object.fromEntries(Object.entries(value).map(([key, each]) => [key, renamed(each, names)]));
  return value;
}

/** Puts copied steps in, with IDs of their own from `first` on, below and beside where they were or at `at`. */
export function paste(graph: Graph, copied: Graph, first: string, at?: { x: number; y: number }) {
  const start = Number(first.slice(1));
  const names = new Map(copied.nodes.map(({ id }, i) => [id, `n${start + i}`]));
  const [left, top] = [Math.min(...copied.nodes.map(({ x }) => x)), Math.min(...copied.nodes.map(({ y }) => y))];
  const move = at ? { x: at.x - left, y: at.y - top } : { x: 40, y: STEP_Y };
  const isBlocked = () => copied.nodes.some(({ x, y }) => isTaken(graph, x + move.x, y + move.y));
  if (!at) while (isBlocked()) move.y += STEP_Y;
  const nodes = copied.nodes.map((step) => ({
    ...step,
    id: names.get(step.id)!,
    x: step.x + move.x,
    y: step.y + move.y,
    params: renamed(step.params, names) as Params,
  }));
  const edges = copied.edges.map(({ from, port, to }) => ({ from: names.get(from)!, port, to: names.get(to)! }));
  return {
    graph: { nodes: [...graph.nodes, ...nodes], edges: [...graph.edges, ...edges] },
    ids: nodes.map((n) => n.id),
  };
}

/**
 * Puts the steps in columns by how far they are from the start, and each further branch on a lane of its own.
 * `heights` are those of the cards as they are drawn.
 */
export function tidy(graph: Graph, kinds: Kinds, heights: Record<string, number> = {}): Graph {
  const order = inOrder(graph, kinds);
  const column = new Map<string, number>();
  const depth = (id: string, open: Set<string>): number => {
    if (column.has(id)) return column.get(id)!;
    if (open.has(id)) return 0;
    const from = linesTo(graph, id).map((line) => depth(line.from, new Set([...open, id])) + 1);
    const found = Math.max(0, ...from);
    column.set(id, found);
    return found;
  };
  for (const { id } of order) depth(id, new Set());

  const lane = new Map<string, number>();
  let free = 0;
  const put = (id: string, wanted: number) => {
    if (lane.has(id)) return;
    lane.set(id, wanted);
    free = Math.max(free, wanted + 1);
    const step = stepOf(graph, id)!;
    const ports = portsOf(step, kinds.get(step.kind), { error: "", empty: "" }).map(({ key }) => key);
    const lines = sortBy(linesFrom(graph, id), ({ port }) => ports.indexOf(port));
    let isFirst = true;
    for (const { to } of lines) {
      if (lane.has(to)) continue;
      put(to, isFirst ? wanted : free);
      isFirst = false;
    }
  };
  for (const { id } of order) put(id, free);

  const tops: number[] = [];
  let top = 0;
  for (let i = 0; i < free; i++) {
    tops.push(top);
    const cards = order.filter(({ id }) => lane.get(id) === i).map(({ id }) => heights[id] ?? STEP_Y - LANE_GAP);
    top += Math.max(STEP_Y - LANE_GAP, ...cards) + LANE_GAP;
  }
  return {
    ...graph,
    nodes: graph.nodes.map((step) => ({ ...step, x: column.get(step.id)! * STEP_X, y: tops[lane.get(step.id)!] })),
  };
}

export type Entry =
  | { type: "step"; step: Step; depth: number }
  /** A way out of the step above. `line` is null while it leads nowhere. */
  | { type: "port"; from: string; port: Port; line: Line | null; depth: number }
  /** The way goes on at a step that is listed elsewhere. */
  | { type: "jump"; line: Line; depth: number };

/** The flow as a list that reads from top to bottom, with the branches of a step below it. */
export function outline(graph: Graph, kinds: Kinds, words: { error: string; empty: string }): Entry[] {
  const found: Entry[] = [];
  const seen = new Set<string>();
  const follow = (line: Line, depth: number) => {
    if (seen.has(line.to)) found.push({ type: "jump", line, depth });
    else write(line.to, depth);
  };
  const write = (id: string, depth: number) => {
    const step = stepOf(graph, id)!;
    seen.add(id);
    found.push({ type: "step", step, depth });
    const ports = portsOf(step, kinds.get(step.kind), words);
    if (ports.length === 1 && linesFrom(graph, id).length <= 1) {
      const [line] = linesFrom(graph, id);
      if (line) follow(line, depth);
      else found.push({ type: "port", from: id, port: ports[0], line: null, depth });
      return;
    }
    for (const port of ports) {
      const lines = linesFrom(graph, id, port.key);
      if (!lines.length) found.push({ type: "port", from: id, port, line: null, depth: depth + 1 });
      for (const line of lines) {
        found.push({ type: "port", from: id, port, line, depth: depth + 1 });
        follow(line, depth + 1);
      }
    }
  };
  for (const { id } of inOrder(graph, kinds)) if (!seen.has(id)) write(id, 0);
  return found;
}
