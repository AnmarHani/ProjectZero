// SPDX-License-Identifier: AGPL-3.0-only

import { BRAND } from "@/projectzero/dashboards/colors";
import type { TReportKind } from "@/projectzero/services/reports.service";

const INK = "var(--bg-layer-3)";

/** A page of each kind, drawn small. Time runs from left to right in both languages, as in the report itself. */
export function KindDrawing({ kind }: { kind: TReportKind }) {
  return (
    <svg aria-hidden viewBox="0 0 88 112" className="h-24 w-auto shrink-0">
      <rect
        x={1}
        y={1}
        width={86}
        height={110}
        rx={4}
        strokeWidth={1}
        fill="var(--bg-surface-1)"
        stroke="var(--border-strong)"
      />
      <rect x={10} y={11} width={34} height={5} rx={2} fill={BRAND} />
      {kind === "plan" ? (
        <>
          {[
            [10, 26, 22],
            [22, 36, 26],
            [34, 46, 20],
            [44, 56, 30],
          ].map(([x, y, width]) => (
            <rect key={y} x={x} y={y} width={width} height={5} rx={2.5} fill={BRAND} opacity={y > 40 ? 0.35 : 1} />
          ))}
          <path d="M 76 69 l 4 4 l -4 4 l -4 -4 Z" fill={BRAND} />
          {[84, 91, 98].map((y) => (
            <rect key={y} x={10} y={y} width={68} height={3} rx={1.5} fill={INK} />
          ))}
        </>
      ) : (
        <>
          <rect x={10} y={24} width={68} height={16} rx={3} fill={BRAND} opacity={0.18} />
          <rect x={14} y={29} width={20} height={3} rx={1.5} fill={BRAND} />
          <rect x={14} y={34} width={52} height={2.5} rx={1.25} fill={INK} />
          <rect x={10} y={48} width={68} height={5} rx={2.5} fill={BRAND} opacity={0.25} />
          <rect x={10} y={48} width={42} height={5} rx={2.5} fill={BRAND} />
          {[
            [10, 22],
            [22, 30],
            [34, 16],
            [46, 34],
            [58, 26],
            [70, 38],
          ].map(([x, height]) => (
            <rect key={x} x={x} y={101 - height} width={8} height={height} rx={1.5} fill={INK} />
          ))}
        </>
      )}
    </svg>
  );
}
