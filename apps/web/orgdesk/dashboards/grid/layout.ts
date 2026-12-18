// SPDX-License-Identifier: AGPL-3.0-only

import { minBy, range, sortBy } from "lodash-es";

/** A widget in the grid. `x` and `y` are its first column and row, counted from 0 at the start side; all are in cells. */
export type TGridWidget = { id: string; x: number; y: number; w: number; h: number; min?: { w: number; h: number } };

export type TCells = Pick<TGridWidget, "x" | "y" | "w" | "h">;

export const COLUMNS = 12;
/** The tallest widget, as the server has it. */
export const MAX_ROWS = 12;

export const between = (least: number, value: number, most: number) => Math.max(least, Math.min(value, most));

export const bottom = ({ y, h }: TCells) => y + h;

const shareColumns = (a: TCells, b: TCells) => a.x < b.x + b.w && b.x < a.x + a.w;

const overlap = (a: TCells, b: TCells) => shareColumns(a, b) && a.y < bottom(b) && b.y < bottom(a);

export const inReadingOrder = <T extends TGridWidget>(widgets: readonly T[]) => sortBy(widgets, ["y", "x"]);

/** Whether both hold the same widgets, in the same cells and the same sequence. */
export const sameCells = (a: readonly TGridWidget[], b: readonly TGridWidget[]) =>
  a.length === b.length &&
  a.every(({ id, x, y, w, h }, i) => {
    const other = b[i];
    return id === other.id && x === other.x && y === other.y && w === other.w && h === other.h;
  });

/** Puts one after the other as high as it can stand below those before it, so none overlap and no row stays empty. */
function stack<T extends TGridWidget>(ordered: readonly T[]): T[] {
  const placed: T[] = [];
  for (const widget of ordered) {
    const above = placed.filter((other) => shareColumns(other, widget)).map(bottom);
    placed.push({ ...widget, y: Math.max(0, ...above) });
  }
  return placed;
}

/** The result in the sequence in which the widgets came. */
function arrange<T extends TGridWidget>(widgets: readonly T[], ordered: readonly T[]): T[] {
  const placed = new Map(stack(ordered).map((widget) => [widget.id, widget]));
  return widgets.map((widget) => placed.get(widget.id) ?? widget);
}

/** Moves every widget up as far as it can. */
export function compact<T extends TGridWidget>(widgets: readonly T[]): T[] {
  return arrange(widgets, inReadingOrder(widgets));
}

/**
 * Takes the widget to a cell. It lands in the nearest row in which it can stand there, the widgets it then covers are
 * pushed down, and theirs in turn. The others keep their sequence, so a widget that is put back changes nothing.
 * `x` and `y` may lie between two cells, as a pointer does.
 */
export function move<T extends TGridWidget>(widgets: readonly T[], id: string, x: number, y: number): T[] {
  const ordered = inReadingOrder(widgets);
  const before = ordered.findIndex((widget) => widget.id === id);
  if (before < 0) return [...widgets];

  const moved = { ...ordered[before], x: between(0, Math.round(x), COLUMNS - ordered[before].w) };
  const others = ordered.filter((widget) => widget.id !== id);
  // The row in which it lands when none, one, two … of the others come before it.
  const rows = [0];
  for (const other of stack(others)) {
    const row = rows[rows.length - 1];
    rows.push(shareColumns(other, moved) ? Math.max(row, bottom(other)) : row);
  }
  const nearest = Math.min(...rows.map((row) => Math.abs(row - y)));
  const places = range(rows.length).filter((at) => Math.abs(rows[at] - y) === nearest);
  const at = minBy(places, (candidate) => Math.abs(candidate - before)) ?? before;
  return arrange(widgets, [...others.slice(0, at), moved, ...others.slice(at)]);
}

/** Gives the widget another size. It keeps its first cell, and what it then covers is pushed down. */
export function resize<T extends TGridWidget>(widgets: readonly T[], id: string, w: number, h: number): T[] {
  const ordered = inReadingOrder(widgets);
  const at = ordered.findIndex((widget) => widget.id === id);
  if (at < 0) return [...widgets];

  const { x, min = { w: 1, h: 1 } } = ordered[at];
  const resized = {
    ...ordered[at],
    w: Math.min(Math.max(min.w, Math.round(w)), COLUMNS - x),
    h: between(min.h, Math.round(h), MAX_ROWS),
  };
  const isCovered = (widget: T) => overlap(widget, resized);
  const earlier = ordered.slice(0, at);
  return arrange(widgets, [
    ...earlier.filter((widget) => !isCovered(widget)),
    resized,
    ...earlier.filter(isCovered),
    ...ordered.slice(at + 1),
  ]);
}

export type TStep = "up" | "down" | "start" | "end" | "wider" | "narrower" | "taller" | "shorter";

/** One step with the keyboard or the menu, or null when there is no room for it. */
export function step<T extends TGridWidget>(widgets: readonly T[], id: string, to: TStep): T[] | null {
  const widget = widgets.find((candidate) => candidate.id === id);
  if (!widget) return null;
  const { x, y, w, h } = widget;
  const taken = (next: T[]) => (sameCells(next, widgets) ? null : next);

  if (to === "start") return taken(move(widgets, id, x - 1, y));
  if (to === "end") return taken(move(widgets, id, x + 1, y));
  if (to === "wider") return taken(resize(widgets, id, w + 1, h));
  if (to === "narrower") return taken(resize(widgets, id, w - 1, h));
  if (to === "taller") return taken(resize(widgets, id, w, h + 1));
  if (to === "shorter") return taken(resize(widgets, id, w, h - 1));

  // Past a widget that stands in the way, up to where it changes its row.
  const rows = to === "up" ? range(y - 1, -1) : range(y + 1, Math.max(...widgets.map(bottom)) + 1);
  for (const row of rows) {
    const next = move(widgets, id, x, row);
    if (next.some((candidate) => candidate.id === id && candidate.y !== y)) return next;
  }
  return null;
}

/** The first gap, in reading order, for a new widget of this size. */
export function place(widgets: readonly TGridWidget[], w: number, h: number): TCells {
  const size = { w: between(1, w, COLUMNS), h: between(1, h, MAX_ROWS) };
  for (let y = 0; ; y++) {
    for (let x = 0; x + size.w <= COLUMNS; x++) {
      const cells = { x, y, ...size };
      if (!widgets.some((widget) => overlap(widget, cells))) return cells;
    }
  }
}

/** One column in reading order, for a phone. */
export function toColumn<T extends TGridWidget>(widgets: readonly T[]): T[] {
  return stack(inReadingOrder(widgets).map((widget) => Object.assign({}, widget, { x: 0, w: COLUMNS })));
}
