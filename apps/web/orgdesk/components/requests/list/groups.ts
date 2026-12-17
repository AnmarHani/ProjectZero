// SPDX-License-Identifier: AGPL-3.0-only

import { REQUEST_STAGES, REQUEST_STATUSES } from "../types";
import type { TRequestRow } from "../types";

export const GROUP_BY = ["stage", "status", "type", "department", "none"] as const;
export const ORDER_BY = ["created", "updated", "title"] as const;

export type TDisplay = {
  groupBy: (typeof GROUP_BY)[number];
  orderBy: (typeof ORDER_BY)[number];
  showClosed: boolean;
};
export const DEFAULT_DISPLAY: TDisplay = { groupBy: "stage", orderBy: "created", showClosed: true };

export type TGroup = { key: string; rows: TRequestRow[] };

const byName = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true });
const ORDERS: Record<TDisplay["orderBy"], (a: TRequestRow, b: TRequestRow) => number> = {
  created: (a, b) => b.created_at.localeCompare(a.created_at),
  updated: (a, b) => b.updated_at.localeCompare(a.updated_at),
  title: (a, b) => byName(a.name, b.name),
};

/** The groups that have requests, with their requests in order. */
export function groupRequests(requests: TRequestRow[], { groupBy, orderBy, showClosed }: TDisplay): TGroup[] {
  const shown = requests.filter(({ od }) => showClosed || od.group !== "closed");
  shown.sort(ORDERS[orderBy]);
  const groups = (keys: readonly string[], keyOf: (row: TRequestRow) => string) =>
    keys.map((key) => ({ key, rows: shown.filter((row) => keyOf(row) === key) })).filter(({ rows }) => rows.length > 0);

  if (groupBy === "none") return groups(["all"], () => "all");
  if (groupBy === "stage") return groups(REQUEST_STAGES, ({ od }) => od.group);
  if (groupBy === "status") return groups(REQUEST_STATUSES, ({ od }) => od.status.standard);

  const names = [...new Map(shown.map(({ od }) => [od[groupBy].id, od[groupBy].label]))];
  names.sort(([, a], [, b]) => byName(a, b));
  return groups(
    names.map(([id]) => id),
    ({ od }) => od[groupBy].id
  );
}
