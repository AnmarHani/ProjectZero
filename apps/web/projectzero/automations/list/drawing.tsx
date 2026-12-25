// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { Kinds } from "../flow/graph";
import { StepIcon } from "../look";
import type { Graph } from "../model";

const [WIDTH, HEIGHT, ICON] = [248, 96, 24];
const PAD = 20;

/** A small picture of the steps and their lines, as they stand on the canvas. */
export function Drawing({ graph, kinds }: { graph: Graph; kinds: Kinds }) {
  const { nodes, edges } = graph;
  const [xs, ys] = [nodes.map(({ x }) => x), nodes.map(({ y }) => y)];
  const [left, top] = [Math.min(...xs), Math.min(...ys)];
  const [wide, high] = [Math.max(...xs) - left, Math.max(...ys) - top];
  // Steps stand closer together here than on the canvas, but never on top of each other.
  const across = Math.min(56 / 280, (WIDTH - ICON - 2 * PAD) / (wide || 1));
  const down = Math.min(36 / 140, (HEIGHT - ICON - PAD) / (high || 1));
  const [startX, startY] = [(WIDTH - ICON - wide * across) / 2, (HEIGHT - ICON - high * down) / 2];
  const places = new Map(nodes.map(({ id, x, y }) => [id, [startX + (x - left) * across, startY + (y - top) * down]]));
  return (
    <span dir="ltr" aria-hidden="true" className="relative block" style={{ width: WIDTH, height: HEIGHT }}>
      <svg width={WIDTH} height={HEIGHT} className="absolute inset-0 text-[var(--border-color-strong-1)]">
        {edges.map(({ from, port, to }) => {
          const [[x1, y1], [x2, y2]] = [places.get(from) ?? [0, 0], places.get(to) ?? [0, 0]];
          const [a, b, c, d] = [x1 + ICON, y1 + ICON / 2, x2, y2 + ICON / 2];
          const middle = (a + c) / 2;
          return (
            <path
              key={`${from}${port}${to}`}
              d={`M${a} ${b} C${middle} ${b} ${middle} ${d} ${c} ${d}`}
              fill="none"
              stroke="currentColor"
              strokeWidth={1.5}
            />
          );
        })}
      </svg>
      {nodes.map(({ id, kind }) => {
        const [x, y] = places.get(id)!;
        return (
          // pz-physical: the drawing always runs from left to right, like the canvas
          <span key={id} className="absolute" style={{ left: x, top: y }}>
            <StepIcon kind={kinds.get(kind)} size="sm" className="ring-2 ring-[var(--background-color-surface-1)]" />
          </span>
        );
      })}
    </span>
  );
}

const MOST = 6;

/** The kinds of the steps in a row, for the list. */
export function Strip({ steps, kinds }: { steps: string[]; kinds: Kinds }) {
  const shown = steps.length > MOST ? steps.slice(0, MOST - 1) : steps;
  return (
    <span dir="ltr" aria-hidden="true" className="flex items-center">
      {shown.map((kind, i) => (
        // The same kind may stand there twice.
        // oxlint-disable-next-line react/no-array-index-key
        <span key={i} className="flex items-center">
          {i > 0 && <span className="h-px w-2 bg-[var(--border-color-strong-1)]" />}
          <StepIcon kind={kinds.get(kind)} size="sm" />
        </span>
      ))}
      {shown.length < steps.length && (
        <span className="ms-1 text-caption-md-medium text-tertiary">+{steps.length - shown.length}</span>
      )}
    </span>
  );
}
