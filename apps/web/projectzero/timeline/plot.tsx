// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useId, useRef, useState, type PointerEvent, type RefObject } from "react";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { Axis, HEADER, tickDays } from "./axis";
import { intervalText } from "./interval";
import {
  ROW,
  box,
  connector,
  dates,
  shift,
  spanOf,
  type Box,
  type Dates,
  type Edge,
  type Motion,
  type Task,
} from "./model";
import type { Move } from "./service";

export type Row = Task & { color?: string; complete: boolean; late: boolean; milestone: boolean };
type Props = {
  container: RefObject<HTMLDivElement | null>;
  rows: Row[];
  edges: Edge[];
  writable: Set<string>;
  first: number;
  today: number;
  scale: number;
  width: number;
  length: number;
  busy: boolean;
  open: (id: string) => void;
  move: (move: Move) => void;
  link: (edge: Edge) => void;
};
type Gesture = { pointer: number; x: number; y: number; scroll: number; top: number } & (
  | { kind: "pan" }
  | { kind: "link" | Motion; task: Task }
);
type Preview = { id: string; dates: Dates } | { id: string; x: number; y: number; target?: string };

/** A bar narrower than this has no room for a name. It stands in the list beside, and in the hint. */
const NAMED = 72;

export function Plot({
  container,
  rows,
  edges,
  writable,
  first,
  today,
  scale,
  width,
  length,
  busy,
  open,
  move,
  link,
}: Props) {
  const { t, currentLocale } = useTranslation();
  const marker = useId();
  const gesture = useRef<Gesture | null>(null);
  const moved = useRef(false);
  const [preview, show] = useState<Preview>();
  const [pan, setPan] = useState(false);
  const arrow = preview && "target" in preview ? preview : undefined;
  const positions = new Map<string, Box>();
  rows.forEach((task, index) => {
    const range = spanOf(preview?.id === task.id && "dates" in preview ? preview.dates : task);
    if (range) positions.set(task.id, box(range, first, scale, index));
  });
  const source = arrow && positions.get(arrow.id);
  const cancel = () => {
    gesture.current = null;
    setPan(false);
    show(undefined);
  };
  useEffect(() => {
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && gesture.current) {
        moved.current = true;
        cancel();
      }
    };
    window.addEventListener("keydown", escape);
    window.addEventListener("blur", cancel);
    return () => {
      window.removeEventListener("keydown", escape);
      window.removeEventListener("blur", cancel);
    };
  }, []);
  const begin = (e: PointerEvent<HTMLElement>, task?: Task, kind: Motion | "link" = "move") => {
    const scroll = container.current;
    e.stopPropagation();
    if (!scroll || e.button !== 0 || !e.isPrimary || gesture.current) return;
    moved.current = false;
    if (task && (busy || !writable.has(task.id))) return;
    const start = {
      pointer: e.pointerId,
      x: e.clientX,
      y: e.clientY,
      scroll: scroll.scrollLeft,
      top: scroll.scrollTop,
    };
    gesture.current = task ? { ...start, kind, task: { ...task } } : { ...start, kind: "pan" };
    e.currentTarget.setPointerCapture(e.pointerId);
    if (!task) setPan(true);
    if (task && kind === "link") {
      const pos = positions.get(task.id);
      if (pos) show({ id: task.id, x: pos.end, y: pos.y, target: undefined });
    }
  };
  const track = (e: PointerEvent<HTMLDivElement>, finish = false) => {
    const start = gesture.current;
    const scroll = container.current;
    if (!start || !scroll || start.pointer !== e.pointerId) return;
    const dx = e.clientX - start.x;
    const dy = e.clientY - start.y;
    if (Math.hypot(dx, dy) >= 3) moved.current = true;
    if (start.kind === "pan") {
      scroll.scrollLeft = start.scroll - dx;
      scroll.scrollTop = start.top - dy;
    } else if (moved.current && writable.has(start.task.id) && !busy) {
      const id = start.task.id;
      if (start.kind === "link") {
        const rect = e.currentTarget.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top - HEADER;
        const targetRow = rows[Math.floor(y / ROW)];
        const point = targetRow && positions.get(targetRow.id);
        const target =
          point &&
          targetRow.id !== id &&
          writable.has(targetRow.id) &&
          Math.abs(x - point.start) < 32 &&
          Math.abs(y - point.y) < ROW / 2
            ? targetRow.id
            : undefined;
        if (finish && target) link({ from: id, to: target, type: "FS", delay: 0 });
        if (!finish) show({ id, x, y, target });
      } else {
        const offset = Math.round((dx + scroll.scrollLeft - start.scroll) / scale);
        const next = shift(start.task, start.kind, offset);
        if (!finish) show({ id, dates: next });
        else if (next.start_date !== start.task.start_date || next.target_date !== start.task.target_date)
          move({ id, ...next, previous: dates(start.task) });
      }
    }
    if (finish) cancel();
  };
  const ticks = tickDays(scale);
  const grid = scale * ticks;
  return (
    <div
      data-timeline-canvas
      className="relative min-h-full shrink-0 select-none"
      style={{
        width: length,
        touchAction: "none",
        cursor: pan ? "grabbing" : "grab",
        backgroundImage: "linear-gradient(to right, var(--border-subtle) 1px, transparent 1px)",
        backgroundSize: `${grid}px 100%`,
        backgroundPositionX: (-first % ticks) * scale,
      }}
      onPointerDown={(e) => begin(e)}
      onPointerMove={(e) => track(e)}
      onPointerUp={(e) => track(e, true)}
      onLostPointerCapture={cancel}
      onPointerCancel={cancel}
    >
      <Axis container={container} scale={scale} first={first} today={today} width={width} />
      <div className="relative" style={{ height: rows.length * ROW }}>
        <div
          className="pointer-events-none absolute inset-x-0 top-0 h-full"
          style={{
            backgroundImage: `linear-gradient(transparent ${ROW - 1}px, var(--border-subtle) 1px)`,
            backgroundSize: `100% ${ROW}px`,
          }}
        />
        {rows.map((task) => {
          const { id } = task;
          const position = positions.get(id);
          if (!position) return null;
          const active = preview?.id === id;
          const editable = writable.has(id) && !busy;
          const hint = preview && active && "dates" in preview ? preview.dates : task;
          const range = intervalText(hint, currentLocale);
          const label = task.milestone ? t("pz-task-types:milestone") + " · " + task.name : task.name;
          const showHandles = editable && "group-hover/bar:opacity-100 group-focus-within/bar:opacity-100";
          return (
            <div
              key={id}
              data-timeline-row={id}
              className={cn(
                "group/bar absolute h-7 rounded-md",
                active ? "z-[9]" : "z-[2] focus-within:z-[5] hover:z-[5]"
              )}
              style={{ top: position.y - 14, insetInlineStart: position.start, width: position.end - position.start }}
            >
              <button
                type="button"
                data-timeline-bar={id}
                aria-label={label}
                title={label + " · " + range}
                className={cn(
                  "flex size-full items-center overflow-hidden rounded-md border bg-surface-1 text-body-xs-medium text-primary focus-visible:ring-2 focus-visible:ring-accent-strong",
                  task.late ? "border-danger-strong" : "border-subtle",
                  editable ? "cursor-grab active:cursor-grabbing" : "cursor-pointer"
                )}
                onPointerDown={(e) => begin(e, task)}
                onClick={(e) => {
                  if (!moved.current || !e.detail) open(id);
                }}
                onKeyDown={(e) => {
                  if (editable && (e.key === "ArrowRight" || e.key === "ArrowLeft")) {
                    e.preventDefault();
                    e.stopPropagation();
                    if (!e.repeat)
                      move({ id, ...shift(task, "move", e.key === "ArrowRight" ? 1 : -1), previous: dates(task) });
                  }
                }}
              >
                <span
                  className={cn(
                    "absolute inset-0 rounded-md opacity-20 group-hover/bar:opacity-30",
                    !task.color && "bg-accent-primary"
                  )}
                  style={{ backgroundColor: task.color }}
                />
                <span
                  className={cn("absolute inset-y-0 start-0 w-1 rounded-s-md", !task.color && "bg-accent-primary")}
                  style={{ backgroundColor: task.color }}
                />
                {task.milestone && (
                  <span
                    data-milestone={id}
                    aria-hidden="true"
                    className="absolute end-2 top-1/2 size-2.5 -translate-y-1/2 rotate-45 rounded-xs bg-accent-primary"
                  />
                )}
                {position.end - position.start >= NAMED && (
                  <bdi className={cn("relative truncate px-3", task.milestone && "pe-6")}>{task.name}</bdi>
                )}
                {task.complete && <span className="absolute inset-x-1 bottom-0 h-0.5 bg-success-primary" />}
              </button>
              {editable && (
                <>
                  {(["start", "end"] as const).map((side) => (
                    <span
                      aria-hidden="true"
                      key={side}
                      {...(side === "start" ? { "data-resize-start": id } : { "data-resize-end": id })}
                      className={cn(
                        "absolute inset-y-0 flex w-2 cursor-ew-resize items-center justify-center opacity-0",
                        side === "start" ? "start-0" : "end-0",
                        showHandles
                      )}
                      onPointerDown={(e) => begin(e, task, side)}
                    >
                      <span className="h-3 w-0.5 rounded bg-current" />
                    </span>
                  ))}
                  <span
                    data-link-start={id}
                    aria-hidden="true"
                    className={cn(
                      "pointer-events-none absolute -start-4 top-1/2 size-3 -translate-y-1/2 rounded-full border-2 border-accent-strong bg-surface-1",
                      arrow && !active ? "opacity-100" : "opacity-0",
                      showHandles,
                      arrow?.target === id && "scale-125 bg-accent-primary"
                    )}
                  />
                  <span
                    data-link-end={id}
                    title={t("pz-timeline:connect")}
                    aria-hidden="true"
                    className={cn(
                      "absolute -end-5 top-1/2 flex size-5 -translate-y-1/2 cursor-crosshair items-center justify-center opacity-0",
                      showHandles
                    )}
                    onPointerDown={(e) => begin(e, task, "link")}
                  >
                    <span className="size-3 rounded-full border-2 border-accent-strong bg-surface-1 hover:bg-accent-primary" />
                  </span>
                </>
              )}
              {active && (
                <span
                  role="status"
                  className="shadow-md pointer-events-none absolute start-0 bottom-full mb-1 rounded-md border border-subtle bg-surface-1 px-2 py-1 text-body-xs-medium whitespace-nowrap"
                >
                  {arrow ? t("pz-timeline:connect") : range}
                </span>
              )}
            </div>
          );
        })}
        <svg
          className="pointer-events-none absolute inset-0 z-[1] overflow-visible text-accent-primary"
          width={length}
          height={rows.length * ROW}
          aria-hidden="true"
        >
          <defs>
            <marker id={marker} markerWidth="6" markerHeight="6" refX="5.8" refY="3" orient="auto">
              <path d="M0 0 L6 3 L0 6 Z" fill="currentColor" />
            </marker>
          </defs>
          {edges.map((edge) => {
            const a = edge.from && positions.get(edge.from);
            const b = edge.to && positions.get(edge.to);
            if (!a || !b) return null;
            return (
              <path
                key={String(edge.from) + edge.to}
                data-dependency-from={edge.from}
                data-dependency-to={edge.to}
                stroke="currentColor"
                strokeWidth="1.6"
                strokeLinejoin="round"
                fill="none"
                markerEnd={`url(#${marker})`}
                d={connector(a, b, edge.type)}
              />
            );
          })}
          {arrow && source && (
            <path
              d={`M${source.end} ${source.y} L${arrow.x} ${arrow.y}`}
              stroke="currentColor"
              strokeWidth="2"
              strokeDasharray="5 3"
              fill="none"
              markerEnd={`url(#${marker})`}
            />
          )}
        </svg>
      </div>
      <div
        data-today-line
        className="pointer-events-none absolute bottom-0 w-0.5 bg-accent-primary"
        style={{ top: HEADER, insetInlineStart: (today - first + 0.5) * scale }}
      />
    </div>
  );
}
