// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

export type Dates = { start_date: string | null; target_date: string | null };
export type Task = Dates & { id: string; name: string };
export type LinkType = "FS" | "SS" | "FF" | "SF";
export type Edge = { from: string | null; to: string | null; type: LinkType; delay: number };
export type Network = { visible: string[]; writable: string[]; edges: Edge[]; milestones?: string[] };
export type Motion = "move" | "start" | "end";
export type Span = { start: number; end: number };
export const ROW = 52;
export const DAY = 86400000;
export const scales = { day: 84, week: 40, month: 16, quarter: 6 };
export type Scale = keyof typeof scales;
export const dayOf = (date: string) => Date.parse(date + "T00:00:00Z") / DAY;
export const iso = (day: number) => new Date(day * DAY).toISOString().slice(0, 10);
export const dates = ({ start_date, target_date }: Dates): Dates => ({ start_date, target_date });

// Keep partial schedules partial when moving them. Dragging a missing edge sets that date.
export function spanOf(task: Dates): Span | null {
  const a = task.start_date ?? task.target_date;
  const b = task.target_date ?? task.start_date;
  if (!a || !b) return null;
  const start = dayOf(a);
  const end = dayOf(b);
  return Number.isFinite(start) && end >= start ? { start, end } : null;
}

export function shift(task: Dates, motion: Motion, offset: number): Dates {
  const span = spanOf(task);
  if (!span || !offset) return dates(task);
  const { start, end } = span;
  if (motion === "start") return { start_date: iso(Math.min(end, start + offset)), target_date: task.target_date };
  if (motion === "end") return { start_date: task.start_date, target_date: iso(Math.max(start, end + offset)) };
  return {
    start_date: task.start_date && iso(start + offset),
    target_date: task.target_date && iso(end + offset),
  };
}

export function extent(items: Dates[], today: number) {
  let start = Infinity;
  let end = -Infinity;
  for (const item of items) {
    const span = spanOf(item);
    if (span) {
      start = Math.min(start, span.start);
      end = Math.max(end, span.end);
    }
  }
  return start === Infinity ? { start: today - 7, end: today + 7 } : { start, end };
}

export function fitScale(span: Span, width: number) {
  return Math.max(0.01, Math.min(scales.day, Math.max(1, width - 80) / (span.end - span.start + 1)));
}

/** The closest of the levels from "Week" on that shows everything, or the widest one. */
export function openingScale(span: Span, width: number) {
  const fit = fitScale(span, width);
  const known = Object.values(scales).filter((scale) => scale <= scales.week);
  return Math.max(...known.filter((scale) => scale <= fit), Math.min(...known));
}

export function visibleNetwork(chunks: Network[], readOnly: boolean) {
  const visible = new Set(chunks.flatMap((chunk) => chunk.visible));
  const milestones = new Set(chunks.flatMap((chunk) => chunk.milestones ?? []).filter((id) => visible.has(id)));
  const writable = new Set(readOnly ? [] : chunks.flatMap((chunk) => chunk.writable).filter((id) => visible.has(id)));
  const edges = new Map<string, Edge>();
  for (const chunk of chunks) {
    for (const edge of chunk.edges) {
      if ((edge.from && !visible.has(edge.from)) || (edge.to && !visible.has(edge.to))) continue;
      if (edge.from || edge.to) edges.set(JSON.stringify([edge.from, edge.to]), edge);
    }
  }
  return { visible, writable, milestones, edges: [...edges.values()] };
}

export type Box = { start: number; end: number; y: number };
export function box(span: Span, first: number, scale: number, row: number): Box {
  const start = (span.start - first) * scale;
  return { start, end: start + Math.max(24, (span.end - span.start + 1) * scale), y: (row + 0.5) * ROW };
}

// Route back-facing arrows through the gutter between rows, outside both bars.
export function connector(source: Box, target: Box, type: LinkType) {
  const fromEnd = type[0] === "F";
  const toStart = type[1] === "S";
  const x1 = fromEnd ? source.end : source.start;
  const x2 = toStart ? target.start : target.end;
  const exit = x1 + (fromEnd ? 12 : -12);
  const entry = x2 + (toStart ? -12 : 12);
  const gutter = source.y + (Math.sign(target.y - source.y) * ROW) / 2;
  const direction = fromEnd ? 1 : -1;
  const middle =
    fromEnd === toStart && direction * (entry - exit) > 0
      ? `H ${(x1 + x2) / 2} V ${target.y}`
      : `H ${exit} V ${gutter} H ${entry} V ${target.y}`;
  return `M ${x1} ${source.y} ${middle} H ${x2}`;
}
