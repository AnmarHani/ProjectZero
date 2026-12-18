// SPDX-License-Identifier: AGPL-3.0-only

import { createContext } from "react";
import type { FocusEvent, KeyboardEvent, PointerEvent, RefObject } from "react";
import { COLUMNS } from "./layout";
import type { TCells, TGridWidget, TStep } from "./layout";

/** A change of the layout that is under way. `layout` is what the grid becomes if it is kept. */
export type TChange<T extends TGridWidget = TGridWidget> = { id: string; by: "move" | "resize" | "keys"; layout: T[] };

/** What following the pointer needs of the grid. */
export type TPointerChange<T extends TGridWidget> = {
  grid: RefObject<HTMLDivElement | null>;
  /** The layout as it is without the change. */
  board: T[];
  rowHeight: number;
  onShow: (change: TChange<T>) => void;
  /** `layout` is null when the person gave up. `from` is where the widget was let go, in cells and parts of them. */
  onEnd: (id: string, from: TCells, layout: T[] | null) => void;
  /** Filled while the pointer is followed. */
  giveUp: RefObject<(() => void) | null>;
};

/** What the header and the menu of a widget do with its place. Null where the widget cannot be arranged. */
export type TArrange = {
  hintId: string;
  onPointerDown: (event: PointerEvent<HTMLElement>) => void;
  onKeyDown: (event: KeyboardEvent<HTMLElement>) => void;
  onBlur: (event: FocusEvent<HTMLElement>) => void;
  /** Null when there is no room for the step. */
  stepper: (to: TStep) => (() => void) | null;
};

export const ArrangeContext = createContext<TArrange | null>(null);

/** Between two widgets, in pixels. */
export const GAP = 10;

/** From one cell to the next in pixels. Columns count from the start side, so `x` is negative in Arabic. */
export const cellSize = (grid: HTMLElement, rowHeight: number) => {
  const { width } = grid.getBoundingClientRect();
  const isMirrored = getComputedStyle(grid).direction === "rtl";
  return { x: ((width + GAP) / COLUMNS) * (isMirrored ? -1 : 1), y: rowHeight + GAP };
};

export const elementOf = (grid: HTMLElement | null, id: string) =>
  grid?.querySelector<HTMLElement>(`:scope > [data-widget="${CSS.escape(id)}"]`);
