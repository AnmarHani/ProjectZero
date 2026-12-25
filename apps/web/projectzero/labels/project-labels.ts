// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { IIssueLabel } from "@plane/types";
import type { TLabelScope } from "./label.service";

export type TProjectLabel = IIssueLabel & { from?: TLabelScope | null; original?: IIssueLabel };

// Keep the original localized view for its other-language name. Plane adds children to the display rows.
function atRoot(row: TProjectLabel): TProjectLabel {
  return { ...row, parent: null, original: row };
}

export function projectOrder(labels: TProjectLabel[]) {
  // Matching an existing name can turn a group or its child into a shared label.
  // Display those separately while keeping all other local groups in Plane's order.
  const shared = labels.filter((row) => row.from);
  const sources = new Set(shared.map((row) => row.id));
  return [
    ...shared.map(atRoot),
    ...labels.filter((row) => !row.from).map((row) => (row.parent && sources.has(row.parent) ? atRoot(row) : row)),
  ];
}

export function projectRead(before: TProjectLabel[], rows: TProjectLabel[]) {
  const removed = new Set(before.map((row) => row.id));
  const shared = new Map<string, TProjectLabel>();
  for (const row of rows) {
    removed.delete(row.id);
    if (row.from) shared.set(row.id, row);
  }
  return { removed, shared };
}
