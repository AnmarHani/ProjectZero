// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TPerson } from "@/projectzero/components/requests/types";

export type TTeam = { id: string; label: string };
export type TCommand = "take" | "join" | "leave";
export type TKind = "request" | "task";
export type TTarget = { kind: TKind; id: string };
export type TTeamState = { team: TTeam | null; assignees: TPerson[]; can: ("set" | TCommand)[] };
export type TTeamItem = TTarget & {
  ref: string;
  name: string;
  place: { kind: string; id: string; label: string };
  status: { group: string; label: string };
  assignees: TPerson[];
  target: { state: string; minutes: number } | null;
  due: string | null;
  can: TCommand[];
};
export type TGroup = { team: TTeam; items: TTeamItem[] };

/** Preserve the order in which work arrived within each group. */
export function unassignedFirst<T extends { assignees: unknown[] }>(items: T[]) {
  return [...items.filter((item) => !item.assignees.length), ...items.filter((item) => item.assignees.length)];
}

export function overviewRows(groups: TGroup[]) {
  return unassignedFirst(groups.flatMap(({ team, items }) => items.map((item) => ({ ...item, team })))).slice(0, 5);
}

export function takenBy(error: { code: string; details: Record<string, unknown> }) {
  if (error.code !== "already_taken") return;
  const by = error.details.by;
  if (typeof by === "string") return by;
  if (by && typeof by === "object" && "display_name" in by && typeof by.display_name === "string")
    return by.display_name;
}
