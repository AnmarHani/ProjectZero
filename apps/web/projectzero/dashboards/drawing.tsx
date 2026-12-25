// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { cn } from "@plane/utils";
import { BRAND, groupColor, palette } from "./colors";
import type { TDrawnCard } from "./types";

/**
 * Small drawings of widgets, always in the same shapes: in the list of dashboards, where a new one starts, and for the
 * looks in the editor. They show what kind of answer there is. They never hold a number.
 */

type TBox = { x: number; y: number; w: number; h: number };
type TLook = Pick<TDrawnCard, "kind" | "display" | "group">;

const INK = "var(--txt-tertiary)";
const FAINT = "var(--txt-placeholder)";
const HEIGHTS = [0.45, 0.72, 0.58, 1, 0.8, 0.62, 0.9, 0.5];
const LENGTHS = [1, 0.78, 0.55, 0.4, 0.24];
const WAVE = [0.35, 0.55, 0.45, 0.72, 0.62, 0.95];
const PARTS = [0.46, 0.3, 0.24];
/** Where a bar of the timeline begins and ends. */
const SPANS = [
  [0, 0.45],
  [0.2, 0.7],
  [0.38, 0.62],
  [0.5, 1],
  [0.1, 0.35],
];
const LOADS = [0.8, 0.5, 1, 0.3, 0.6, 0.9, 0.4, 0.7, 0.5, 0.3, 0.7, 0.6];

const KNOWN: Record<string, [string, string[]]> = {
  state__group: ["state__group", ["completed", "started", "unstarted"]],
  state_id: ["state__group", ["completed", "started", "unstarted"]],
  priority: ["priority", ["urgent", "high", "medium", "low", "none"]],
  status: ["status", ["resolved", "open", "waiting_for_approval", "waiting_for_requester", "closed"]],
};

function colorsOf({ kind, group }: TLook): string[] {
  const [groupedBy, keys] = KNOWN[group ?? ""] ?? [];
  if (keys) return keys.map((key) => groupColor(groupedBy, key, null) ?? BRAND);
  return kind === "pie" || group === "labels__id" ? [0, 1, 2, 3].map(palette) : [BRAND];
}

const Bar = ({ fill, opacity, ...box }: TBox & { fill: string; opacity?: number }) => (
  <rect
    x={box.x}
    y={box.y}
    width={Math.max(0, box.w)}
    height={Math.max(0, box.h)}
    rx={Math.min(1.2, box.h / 2)}
    fill={fill}
    opacity={opacity}
  />
);

/** Lines of text, as many as fit. */
function Lines({ x, y, w, h, mark }: TBox & { mark?: string[] }) {
  const count = Math.max(1, Math.min(5, Math.floor(h / 6)));
  return Array.from({ length: count }, (_, index) => (
    <g key={index}>
      {mark && <circle cx={x + 1.5} cy={y + index * 6 + 1.5} r={1.5} fill={mark[index % mark.length]} />}
      <Bar
        x={x + (mark ? 5 : 0)}
        y={y + index * 6 + 0.5}
        w={(w - (mark ? 5 : 0)) * [0.92, 0.7, 0.82, 0.6, 0.76][index]}
        h={2}
        fill={FAINT}
        opacity={0.55}
      />
    </g>
  ));
}

function Parts({ box, colors, solid }: { box: TBox; colors: string[]; solid: boolean }) {
  const outer = Math.min(box.h, box.w) / 2;
  const radius = solid ? outer / 2 : outer * 0.78;
  const width = solid ? outer : outer * 0.44;
  const length = 2 * Math.PI * radius;
  const hasLegend = box.w > box.h * 1.7;
  const middle = { x: hasLegend ? box.x + outer : box.x + box.w / 2, y: box.y + box.h / 2 };
  let start = 0;
  return (
    <>
      {PARTS.map((share, index) => {
        const from = start;
        start += share;
        return (
          <circle
            key={share}
            cx={middle.x}
            cy={middle.y}
            r={radius}
            fill="none"
            stroke={colors[index % colors.length]}
            strokeWidth={width}
            strokeDasharray={`${share * length - 0.8} ${length}`}
            strokeDashoffset={-from * length}
            transform={`rotate(-90 ${middle.x} ${middle.y})`}
          />
        );
      })}
      {hasLegend && (
        <Lines x={box.x + outer * 2 + 6} y={box.y + box.h / 2 - 8} w={box.w - outer * 2 - 6} h={18} mark={colors} />
      )}
    </>
  );
}

/** Time runs from left to right in both languages, also in a drawing that is turned around for Arabic. */
const OverTime = ({ children }: { children: ReactNode }) => (
  <g className="origin-center [transform-box:fill-box] rtl:-scale-x-100">{children}</g>
);

function shape(look: TLook, box: TBox): ReactNode {
  const { x, y, w, h } = box;
  const colors = colorsOf(look);
  switch (look.kind) {
    case "number": {
      const line = { x: x + w * 0.52, w: w * 0.48 };
      return (
        <>
          <Bar x={x} y={y + h / 2 - 3} w={w * 0.34} h={6} fill={INK} />
          <OverTime>
            <polyline
              points={WAVE.map((at, index) => `${line.x + (line.w * index) / 5},${y + h - at * Math.min(h, 12)}`).join(
                " "
              )}
              fill="none"
              stroke={BRAND}
              strokeWidth={1.4}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </OverTime>
        </>
      );
    }
    case "bar": {
      if (look.display === "ranked") {
        const count = Math.max(2, Math.min(5, Math.floor(h / 6)));
        return LENGTHS.slice(0, count).map((length, index) => (
          <g key={length}>
            <Bar x={x} y={y + (h / count) * index + 1} w={w * 0.22} h={2} fill={FAINT} opacity={0.55} />
            <Bar
              x={x + w * 0.28}
              y={y + (h / count) * index}
              w={w * 0.72 * length}
              h={4}
              fill={colors[index % colors.length]}
            />
          </g>
        ));
      }
      const count = w > 60 ? 8 : 5;
      const step = w / count;
      return (
        <OverTime>
          {HEIGHTS.slice(0, count).map((height, index) => (
            <Bar
              key={height}
              x={x + step * index + step * 0.18}
              y={y + h * (1 - height)}
              w={step * 0.64}
              h={h * height}
              fill={colors[index % colors.length]}
            />
          ))}
        </OverTime>
      );
    }
    case "line": {
      const points = WAVE.map((at, index) => `${x + (w * index) / 5},${y + h * (1 - at)}`).join(" ");
      return (
        <OverTime>
          <polygon points={`${x},${y + h} ${points} ${x + w},${y + h}`} fill={BRAND} opacity={0.12} />
          <polyline
            points={points}
            fill="none"
            stroke={BRAND}
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </OverTime>
      );
    }
    case "pie": {
      if (look.display !== "battery") return <Parts box={box} colors={colors} solid={look.display === "pie"} />;
      let start = 0;
      return (
        <>
          {PARTS.map((share, index) => {
            const from = start;
            start += share;
            return (
              <Bar key={share} x={x + w * from} y={y} w={w * share - 1} h={5} fill={colors[index % colors.length]} />
            );
          })}
          <Lines x={x} y={y + 10} w={w * 0.8} h={h - 10} mark={colors} />
        </>
      );
    }
    case "progress":
    case "goal": {
      if (h < 20) return <Track x={x} y={y + h / 2 - 2} w={w} h={4} share={0.62} />;
      const radius = Math.min(h, w) / 2 - 3;
      const length = 2 * Math.PI * radius;
      const middle = { cx: x + w / 2, cy: y + h / 2, r: radius, fill: "none", strokeWidth: 5 };
      return (
        <>
          <circle {...middle} stroke={FAINT} opacity={0.3} />
          <circle
            {...middle}
            stroke={BRAND}
            strokeLinecap="round"
            strokeDasharray={`${length * 0.62} ${length}`}
            transform={`rotate(-90 ${middle.cx} ${middle.cy})`}
          />
        </>
      );
    }
    case "timeline": {
      const count = Math.max(2, Math.min(5, Math.floor(h / 6)));
      return (
        <OverTime>
          {SPANS.slice(0, count).map(([from, to], index) => (
            <Track
              key={from}
              x={x + w * from}
              y={y + (h / count) * index + 0.5}
              w={w * (to - from)}
              h={3.6}
              share={[1, 0.7, 0.4, 0, 1][index]}
            />
          ))}
          <line x1={x + w * 0.54} x2={x + w * 0.54} y1={y - 1} y2={y + h} stroke={INK} strokeWidth={0.8} />
        </OverTime>
      );
    }
    case "workload": {
      const rows = Math.max(2, Math.min(3, Math.floor(h / 7)));
      const cell = (w * 0.8) / 4;
      return LOADS.slice(0, rows * 4).map((share, index) => {
        const at = { x: x + w * 0.2 + (index % 4) * cell, y: y + (h / rows) * Math.floor(index / 4) };
        return (
          // oxlint-disable-next-line react/no-array-index-key -- a fixed drawing
          <g key={index}>
            {index % 4 === 0 && <circle cx={x + 3} cy={at.y + 2} r={2} fill={FAINT} opacity={0.7} />}
            <Track x={at.x} y={at.y} w={cell - 3} h={4} share={share} over={share === 1} />
          </g>
        );
      });
    }
    case "calendar":
      return Array.from({ length: 21 }, (_, index) => (
        // oxlint-disable-next-line react/no-array-index-key -- a fixed drawing
        <rect
          key={index}
          x={x + (w / 7) * (index % 7) + 0.6}
          y={y + (h / 3) * Math.floor(index / 7) + 0.6}
          width={w / 7 - 1.2}
          height={h / 3 - 1.2}
          rx={1}
          fill={index % 4 === 1 ? BRAND : FAINT}
          opacity={index % 4 === 1 ? 0.8 : 0.25}
        />
      ));
    case "table":
    case "task_list":
      return (
        <Lines
          {...box}
          mark={look.kind === "task_list" ? [look.group === "late" ? "var(--bg-danger-primary)" : INK] : undefined}
        />
      );
    default:
      return <Lines {...box} />;
  }
}

const Track = ({ share, over, ...box }: TBox & { share: number; over?: boolean }) => (
  <>
    <Bar {...box} fill={BRAND} opacity={0.22} />
    <Bar {...box} w={box.w * share} fill={over ? "var(--bg-danger-primary)" : BRAND} />
  </>
);

/** One widget, for a choice between looks or questions. */
export function WidgetDrawing({ className, ...look }: TLook & { className?: string }) {
  return (
    <svg viewBox="0 0 64 36" aria-hidden className={cn("shrink-0 rtl:-scale-x-100", className)}>
      {shape(look, { x: 4, y: 4, w: 56, h: 28 })}
    </svg>
  );
}

const COLUMN = 20;
const ROW = 22;
const SHOWN_ROWS = 7;

/** A dashboard as it is laid out: which widgets stand where, how large they are, and the colours they have. */
export function BoardDrawing({ cards, className }: { cards: TDrawnCard[]; className?: string }) {
  return (
    <svg
      viewBox={`0 0 ${12 * COLUMN} ${SHOWN_ROWS * ROW - 2}`}
      preserveAspectRatio="xMidYMin slice"
      aria-hidden
      className={cn("block w-full rtl:-scale-x-100", className)}
    >
      {cards
        .filter(({ layout }) => layout.y < SHOWN_ROWS)
        .map(({ layout, ...look }) => {
          const box = {
            x: layout.x * COLUMN + 1,
            y: layout.y * ROW + 1,
            w: layout.w * COLUMN - 2.5,
            h: layout.h * ROW - 2.5,
          };
          return (
            <g key={`${layout.x}-${layout.y}`}>
              <rect
                x={box.x}
                y={box.y}
                width={box.w}
                height={box.h}
                rx={2.5}
                fill="var(--bg-surface-1)"
                stroke="var(--border-subtle)"
                strokeWidth={0.75}
              />
              <Bar x={box.x + 4} y={box.y + 3.5} w={Math.min(34, box.w * 0.4)} h={2} fill={FAINT} opacity={0.8} />
              {shape(look, { x: box.x + 4, y: box.y + 8.5, w: box.w - 8, h: box.h - 12 })}
            </g>
          );
        })}
    </svg>
  );
}
