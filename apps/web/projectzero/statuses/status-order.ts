// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TStatus, TStatusPreview } from "./status-set.service";

export const STATUS_GROUPS = ["backlog", "unstarted", "started", "blocked", "completed", "cancelled"] as const;

export function moveStatus(rows: TStatus[], from: string, to: string, edge: "before" | "after") {
  const source = rows.find((row) => row.id === from);
  const target = rows.find((row) => row.id === to);
  if (!source || !target || from === to || source.group !== target.group) return undefined;

  const group = rows.filter((row) => row.group === source.group && row.id !== from);
  const insertion = group.findIndex((row) => row.id === to);
  group.splice(insertion + Number(edge === "after"), 0, source);
  let offset = 0;
  const ids = rows.map((row) => (row.group === source.group ? group[offset++].id : row.id));
  return ids.some((id, index) => id !== rows[index].id) ? ids : undefined;
}

export function isRequiredStatus(status: TStatus, rows: TStatus[]) {
  return (
    (status.group === "unstarted" || status.group === "completed") &&
    !rows.some((row) => row.group === status.group && row.id !== status.id)
  );
}

export function completeMapping(preview: TStatusPreview, choices: Record<string, string>) {
  const pairs = preview.map.map(({ from, to }) => [from.id, to?.id || choices[from.id]] as const);
  return pairs.every(([, id]) => id) ? Object.fromEntries(pairs) : undefined;
}
