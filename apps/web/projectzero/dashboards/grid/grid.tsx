// SPDX-License-Identifier: AGPL-3.0-only

import { memo, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useTranslation } from "@plane/i18n";
import useSize from "@/hooks/use-window-size";
import { ArrangeContext, elementOf, GAP } from "./context";
import type { TArrange, TChange, TPointerChange } from "./context";
import { bottom, compact, inReadingOrder, sameCells, step, toColumn } from "./layout";
import type { TCells, TGridWidget, TStep } from "./layout";
import { Outline, OUTLINE } from "./outline";
import { usePointerMove } from "./use-pointer-move";
import { usePointerResize } from "./use-pointer-resize";
import type { TEdge } from "./use-pointer-resize";
import { useSlide } from "./use-slide";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "./grid.css";

type Props<T extends TGridWidget> = {
  widgets: T[];
  canEdit: boolean;
  /** Once for every change that was kept, with all widgets. Hand them back in `widgets` at once, then save. */
  onChange: (widgets: T[]) => void;
  /** The whole widget with its frame, as high as its cells. Its header is `ProjectZeroWidgetHeader`. */
  renderWidget: (id: string) => ReactNode;
  /** In pixels. */
  rowHeight?: number;
};

const EDGES: TEdge[] = ["end", "bottom", "corner"];

/** Without and with Shift, in a page that is written from left to right. */
const KEYS: Record<string, [TStep, TStep]> = {
  ArrowUp: ["up", "shorter"],
  ArrowDown: ["down", "taller"],
  ArrowLeft: ["start", "narrower"],
  ArrowRight: ["end", "wider"],
};
const MIRRORED: Record<string, string> = { ArrowLeft: "ArrowRight", ArrowRight: "ArrowLeft" };

/** Drawn again only when the dashboard says so, not while a widget is moved. */
const Content = memo(function Content({ id, renderWidget }: { id: string; renderWidget: (id: string) => ReactNode }) {
  return renderWidget(id);
});

/** The widgets of a dashboard on twelve columns. They are arranged by pointer, by keyboard and from their menu. */
export function ProjectZeroDashboardGrid<T extends TGridWidget>(props: Props<T>) {
  const { widgets, canEdit, onChange, renderWidget, rowHeight = 92 } = props;
  const { t } = useTranslation();
  const hintId = useId();
  const isWide = useSize()[0] >= 768;
  const isArranged = canEdit && isWide;

  const [change, setChange] = useState<TChange<T> | null>(null);
  const [said, setSaid] = useState("");
  const grid = useRef<HTMLDivElement>(null);
  const giveUp = useRef<(() => void) | null>(null);
  /** The widget that the keyboard or the menu has just changed. */
  const changed = useRef<string | null>(null);

  const board = useMemo(() => (isWide ? compact(widgets) : toColumn(widgets)), [widgets, isWide]);
  const layout = change?.layout ?? board;
  const held = change && change.by !== "keys" ? change.id : null;
  const landing = layout.find(({ id }) => id === held);

  // A widget in the hand keeps its own cell; the outline stands where it will land.
  const cells = new Map<string, TCells>(
    layout.map((widget) => [widget.id, (widget.id === held && board.find(({ id }) => id === held)) || widget])
  );

  const placeOf = (widgetId: string, of: T[]) => {
    const widget = of.find(({ id }) => id === widgetId);
    return widget
      ? t("pz-dashboard-grid:place", { row: widget.y + 1, column: widget.x + 1, width: widget.w, height: widget.h })
      : "";
  };
  const end = (id: string, next: T[] | null) => {
    setChange(null);
    setSaid(next ? t("pz-dashboard-grid:kept", { place: placeOf(id, next) }) : placeOf(id, board));
    if (next && !sameCells(next, board)) onChange(next);
  };

  /** Of the latest drawing, for a pointer that was pressed some time ago. */
  const latestEnd = useRef(end);
  useLayoutEffect(() => {
    latestEnd.current = end;
  });

  const seen = useRef(cells);
  const pointerChange: TPointerChange<T> = {
    grid,
    board,
    rowHeight,
    giveUp,
    onShow: setChange,
    onEnd: (id, from, next) => {
      seen.current.set(id, from);
      latestEnd.current(id, next);
    },
  };
  const startMove = usePointerMove(pointerChange);
  const startResize = usePointerResize(pointerChange);

  // A change on top of a layout that is no longer there is given up.
  const fixed = JSON.stringify([isArranged, rowHeight, board.map(({ id, x, y, w, h }) => [id, x, y, w, h])]);
  useEffect(
    () => () => {
      giveUp.current?.();
      setChange(null);
    },
    [fixed]
  );

  // The page does not get shorter under the pointer.
  const tallest = useRef(0);
  useLayoutEffect(() => {
    tallest.current = isArranged ? Math.max(tallest.current, ...layout.map(bottom)) : 0;
    const height = tallest.current * (rowHeight + GAP) - GAP;
    if (grid.current) grid.current.style.minHeight = height > 0 ? `${height}px` : "";
    if (changed.current) elementOf(grid.current, changed.current)?.scrollIntoView({ block: "nearest" });
    changed.current = null;
  });

  useSlide(grid, seen, landing ? new Map(cells).set(OUTLINE, landing) : cells, rowHeight, isWide);

  const arrangeOf = (id: string): TArrange => ({
    hintId,
    onPointerDown: (event) => {
      const target = event.target as Element;
      // Events of an open menu come here too, although it is drawn elsewhere.
      if (!event.currentTarget.contains(target) || target.closest("a, button, input")) return;
      if (!event.isPrimary || event.button !== 0) return;
      // What the keys did is kept first, as when the focus leaves.
      if (change) end(change.id, change.layout);
      else startMove(event, id);
    },
    onKeyDown: (event) => {
      if (event.target !== event.currentTarget || held) return;
      if (change && (event.key === "Enter" || event.key === "Escape")) {
        event.preventDefault();
        event.stopPropagation();
        changed.current = id;
        end(id, event.key === "Enter" ? change.layout : null);
        return;
      }
      const isMirrored = getComputedStyle(event.currentTarget).direction === "rtl";
      const keys = KEYS[(isMirrored && MIRRORED[event.key]) || event.key];
      if (!keys || event.altKey || event.ctrlKey || event.metaKey) return;
      event.preventDefault();
      const next = step(layout, id, keys[event.shiftKey ? 1 : 0]);
      if (!next) return;
      changed.current = id;
      setChange({ id, by: "keys", layout: next });
      setSaid(placeOf(id, next));
    },
    onBlur: (event) => {
      // Another window may come to the front without the focus leaving the header.
      if (change?.by === "keys" && document.activeElement !== event.currentTarget) end(id, change.layout);
    },
    stepper: (to) => {
      const next = step(board, id, to);
      if (!next) return null;
      return () => {
        changed.current = id;
        end(id, next);
      };
    },
  });

  return (
    <>
      <div
        ref={grid}
        className="dashboard-grid"
        data-arranging={!!change || undefined}
        style={{ gridAutoRows: rowHeight }}
      >
        {inReadingOrder(board).map(({ id }) => {
          const { x, y, w, h } = cells.get(id) ?? { x: 0, y: 0, w: 1, h: 1 };
          return (
            <div
              key={id}
              data-widget={id}
              data-changing={change?.id === id ? change.by : undefined}
              className="dashboard-widget"
              style={{ gridColumn: `${x + 1} / span ${w}`, gridRow: `${y + 1} / span ${h}` }}
            >
              <ArrangeContext value={isArranged ? arrangeOf(id) : null}>
                <Content id={id} renderWidget={renderWidget} />
              </ArrangeContext>
              {isArranged &&
                EDGES.map((edge) => (
                  // The keyboard and the menu do the same.
                  <div
                    key={edge}
                    aria-hidden
                    data-edge={edge}
                    className="dashboard-edge"
                    onPointerDown={(event) => {
                      if (event.isPrimary && event.button === 0) startResize(event, id, edge);
                    }}
                  />
                ))}
            </div>
          );
        })}
        {change && landing && <Outline by={change.by} cells={landing} />}
      </div>
      {isArranged && (
        <>
          <p
            id={hintId}
            className="dashboard-hint fixed inset-x-4 bottom-4 z-30 mx-auto w-fit rounded-md border-sm border-subtle-1 bg-layer-2 px-2 py-1.5 text-caption-md-regular text-primary shadow-overlay-200"
          >
            {t("pz-dashboard-grid:hint")}
          </p>
          <p aria-live="polite" className="sr-only">
            {said}
          </p>
        </>
      )}
    </>
  );
}
