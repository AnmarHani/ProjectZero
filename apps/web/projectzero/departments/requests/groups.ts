// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TLogoProps } from "@plane/types";
import type { TPerson, TRequestRow, TRequestStatus } from "@/projectzero/components/requests/types";

export const FILTERS = ["all", "waiting_for_approval", "open", "in_progress", "resolved", "late"] as const;
export const GROUPS = ["status", "type", "team", "resolver", "priority", "requester"] as const;

export type TFilter = (typeof FILTERS)[number];
export type TGroup = (typeof GROUPS)[number];
export type TCounts = Record<TFilter, number>;
/** One of the department's own statuses. Several may mean the same standard one. */
export type TStatus = { id: string; standard: TRequestStatus; label: string };
export type TRow = {
  id: string;
  ref: string;
  name: string;
  type: { id: string; label: string; category: "request" | "issue"; logo_props: TLogoProps };
  status: TStatus;
  step: {
    number: number;
    of: number;
    name: string;
    waiting_for: string[];
    since: string;
    late_minutes: number | null;
  } | null;
  requester: TPerson | null;
  team: { id: string; label: string } | null;
  assignees: TPerson[];
  target: { kind: "respond" | "resolve"; state: string; minutes: number } | null;
  due_at: string | null;
  submitted_at: string;
  priority: TRequestRow["priority"];
  can: ("take" | "assign" | "status")[];
};

/** Between these a person moves a request by hand. */
const WORKING = new Set<TRequestStatus>(["open", "in_progress", "waiting_for_requester", "resolved"]);
// In work without a resolver it would be in nobody's list. The status menu on the request refuses it as well.
const NEEDS_RESOLVER = new Set<TRequestStatus>(["in_progress", "waiting_for_requester"]);

export function canMove(row: TRow, to: TStatus) {
  return (
    row.can.includes("status") &&
    to.id !== row.status.id &&
    WORKING.has(to.standard) &&
    (row.assignees.length > 0 || !NEEDS_RESOLVER.has(to.standard))
  );
}

/** The columns of the board: the department's statuses that hold a request or may take one. */
export function columnsOf(rows: TRow[], statuses: TStatus[]) {
  return statuses
    .map((status) => ({ status, rows: rows.filter((row) => row.status.id === status.id) }))
    .filter((column) => column.rows.length || WORKING.has(column.status.standard));
}

export function settings(params: URLSearchParams) {
  return {
    filter: FILTERS.find((one) => one === params.get("filter")) ?? "all",
    group: GROUPS.find((one) => one === params.get("group")) ?? "status",
    type: params.get("type") || undefined,
    team: params.get("team") || undefined,
  };
}

function keysOf(row: TRow, group: TGroup): string[] {
  switch (group) {
    case "status":
      return [row.status.standard];
    case "priority":
      return [row.priority ?? "none"];
    case "type":
      return [row.type.id];
    case "team":
      return [row.team?.id ?? ""];
    case "requester":
      return [row.requester?.id ?? ""];
    case "resolver":
      return row.assignees.length ? row.assignees.map(({ id }) => id) : [""];
  }
}

/** Keep the server's order inside each group. A shared request belongs under each resolver. */
export function groupsOf(rows: TRow[], by: TGroup) {
  const groups = new Map<string, TRow[]>();
  for (const row of rows) {
    for (const key of keysOf(row, by)) {
      const group = groups.get(key);
      if (group) group.push(row);
      else groups.set(key, [row]);
    }
  }
  return Array.from(groups, ([key, grouped]) => ({ key, rows: grouped }));
}
