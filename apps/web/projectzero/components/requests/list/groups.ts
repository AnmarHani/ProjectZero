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

/** The groups of `keys` that have rows, in this order. */
export const groupsOf = <TRow>(rows: TRow[], keys: readonly string[], keyOf: (row: TRow) => string) =>
  keys.map((key) => ({ key, rows: rows.filter((row) => keyOf(row) === key) })).filter((group) => group.rows.length > 0);

/** The ID of each, once, in the order of their names. */
export function idsByName(named: { id: string; label: string }[]): string[] {
  const names = [...new Map(named.map(({ id, label }) => [id, label]))];
  names.sort(([, a], [, b]) => byName(a, b));
  return names.map(([id]) => id);
}

const ORDERS: Record<TDisplay["orderBy"], (a: TRequestRow, b: TRequestRow) => number> = {
  created: (a, b) => b.created_at.localeCompare(a.created_at),
  updated: (a, b) => b.updated_at.localeCompare(a.updated_at),
  title: (a, b) => byName(a.name, b.name),
};

/** The groups that have requests, with their requests in order. */
export function groupRequests(requests: TRequestRow[], { groupBy, orderBy, showClosed }: TDisplay): TGroup[] {
  const shown = requests.filter(({ pz }) => showClosed || pz.group !== "closed");
  shown.sort(ORDERS[orderBy]);
  if (groupBy === "none") return groupsOf(shown, ["all"], () => "all");
  if (groupBy === "stage") return groupsOf(shown, REQUEST_STAGES, ({ pz }) => pz.group);
  if (groupBy === "status") return groupsOf(shown, REQUEST_STATUSES, ({ pz }) => pz.status.standard);
  return groupsOf(shown, idsByName(shown.map(({ pz }) => pz[groupBy])), ({ pz }) => pz[groupBy].id);
}
