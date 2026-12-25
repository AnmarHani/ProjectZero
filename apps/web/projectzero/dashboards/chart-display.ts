// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { sortBy } from "lodash-es";
import { MOST_PARTS } from "./series";
import type { TSeries } from "./series";
import type { TCardKind, TCardSpec } from "./types";

/** What a letter of a name below a column takes, in pixels. */
const LETTER = 7;

/**
 * Whether the bars of a widget lie, so that each has its whole name beside it. Steps of time always stand. Few groups
 * with short names may stand too, and lie where the widget gets too narrow for them.
 */
export function looksLikeList(spec: TCardSpec, { points }: Pick<TSeries, "points">, width: number): boolean {
  if (spec.group_by?.bucket) return false;
  if (spec.display === "ranked" || points.length > MOST_PARTS) return true;
  const longest = Math.max(0, ...points.map(({ name }) => name.length));
  return width > 0 && longest * LETTER + 8 > (width - 40) / Math.max(1, points.length);
}

export function canSegment(spec: TCardSpec) {
  const fn = spec.measures?.[0]?.fn;
  return fn === "count" || fn === "sum";
}

export function displayFor(kind: TCardKind, spec: TCardSpec): TCardSpec["display"] {
  if (kind === "bar" && spec.display === "ranked") return "ranked";
  if (kind === "pie" && spec.display === "pie") return "pie";
  if (kind === "pie" && spec.display === "battery" && canSegment(spec)) return "battery";
  return undefined;
}

/** A signed axis for one measure. The zero line moves so negative values extend before it. */
export function barScale(values: (number | null)[]) {
  const finite = values.filter((value): value is number => value !== null && Number.isFinite(value));
  const min = Math.min(0, ...finite);
  const max = Math.max(0, ...finite);
  const extent = max - min || 1;
  const zero = -min / extent;
  return (value: number | null) => {
    if (value === null || !Number.isFinite(value)) return null;
    return { start: (Math.min(0, value) - min) / extent, width: Math.abs(value) / extent, zero };
  };
}

/** Percentages describe the groups shown. One item can contribute to more than one group. */
export function segmentShares(values: (number | null)[]) {
  const parts: number[] = [];
  for (const value of values) {
    if (value === null || !Number.isFinite(value) || value < 0) return null;
    parts.push(value);
  }
  const total = parts.reduce((sum, value) => sum + value, 0);
  if (!total || !Number.isFinite(total)) return null;
  const ratios = parts.map((value) => value / total);
  // Assign remaining tenths by largest fractional remainder so displayed shares always sum to 100%.
  const tenths = ratios.map((ratio) => Math.floor(ratio * 1000));
  const remaining = 1000 - tenths.reduce((sum, value) => sum + value, 0);
  const order = sortBy(
    ratios.map((_, index) => index),
    (index) => tenths[index] - ratios[index] * 1000
  );
  for (const index of order.slice(0, remaining)) tenths[index]++;
  return ratios.map((ratio, index) => ({ ratio, rounded: tenths[index] / 1000 }));
}
