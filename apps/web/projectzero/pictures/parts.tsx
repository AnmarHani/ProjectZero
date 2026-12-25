// SPDX-License-Identifier: AGPL-3.0-only

import type { CSSProperties, ReactNode, SVGProps } from "react";

/* The colours of the app itself, so a drawing follows the theme and the organization's colour. */
export const PAPER = "var(--bg-surface-1)";
export const EDGE = "var(--border-subtle-1)";
export const GREY = "var(--bg-layer-3)";
export const INK = "var(--txt-icon-placeholder)";
export const TEAL = "var(--bg-accent-primary)";
export const AMBER = "var(--pz-amber)";
const ON_TEAL = "var(--txt-on-color)";

type TMotion = "show" | "grow" | "write" | "draw" | "travel";
type TStops = { from?: string; a?: string; b?: string; c?: string };

/** `wait` is in seconds. `from`, `a`, `b` and `c` are distances such as "0 12px". */
export const motion = (kind: TMotion, wait = 0, stops: TStops = {}) => ({
  "data-motion": kind,
  style: {
    "--pz-wait": `${wait}s`,
    ...(stops.from && { "--pz-from": stops.from }),
    ...(stops.a && { "--pz-a": stops.a }),
    ...(stops.b && { "--pz-b": stops.b }),
    ...(stops.c && { "--pz-c": stops.c }),
  } as CSSProperties,
});

type TBox = { x: number; y: number; w: number; h: number };

export const Sheet = ({ x, y, w, h, r = 10, ...rest }: TBox & { r?: number } & SVGProps<SVGRectElement>) => (
  <rect x={x} y={y} width={w} height={h} rx={r} fill={PAPER} stroke={EDGE} {...rest} />
);

/** A line of text. */
export const Line = ({
  x,
  y,
  w,
  h = 7,
  fill = GREY,
  ...rest
}: Omit<TBox, "h"> & { h?: number } & SVGProps<SVGRectElement>) => (
  <rect x={x} y={y} width={w} height={h} rx={h / 2} fill={fill} {...rest} />
);

export const Face = ({ x, y, r = 14, fill = TEAL }: { x: number; y: number; r?: number; fill?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${r / 14})`}>
    <circle r="14" fill={fill} />
    <circle cy="-3.5" r="4.5" fill={ON_TEAL} />
    <path d="M-8 9.5a8 7.5 0 0 1 16 0a14 14 0 0 1-16 0Z" fill={ON_TEAL} />
  </g>
);

export const Tick = ({ x, y, r = 10, fill = TEAL }: { x: number; y: number; r?: number; fill?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${r / 10})`}>
    <circle r="10" fill={fill} />
    <path
      className="pz-check"
      d="M-4.2 .4l3 3 5.4-6"
      fill="none"
      stroke={ON_TEAL}
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </g>
);

/** The app's window: a sidebar, and room for what the drawing is about. */
export const Window = ({ children }: { children?: ReactNode }) => (
  <>
    <Sheet x={44} y={28} w={392} h={260} r={14} />
    <path d="M44 42a14 14 0 0 1 14-14h70v242H44Z" fill={GREY} opacity=".55" />
    <Line x={60} y={48} w={44} fill={TEAL} />
    {[74, 94, 114, 134].map((y) => (
      <Line key={y} x={60} y={y} w={y === 94 ? 50 : 40} h={6} fill={INK} opacity=".45" />
    ))}
    {children}
  </>
);
