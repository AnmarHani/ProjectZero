// SPDX-License-Identifier: AGPL-3.0-only

import { ISSUE_PRIORITIES } from "@plane/constants";
import { groupsOf, idsByName } from "../list/groups";
import { REQUEST_STATUSES } from "../types";
import type { TResolveRow } from "../types";

export const GROUP_BY = ["assignment", "status", "type", "priority"] as const;

export type TResolveDisplay = { groupBy: (typeof GROUP_BY)[number] };
export const DEFAULT_DISPLAY: TResolveDisplay = { groupBy: "assignment" };

export type TResolveGroup = { key: string; rows: TResolveRow[] };

const PRIORITIES = ISSUE_PRIORITIES.map(({ key }) => key);

/** The groups that have requests. In each they stay in the order of the server, the longest waiting first. */
export function groupToResolve(rows: TResolveRow[], { groupBy }: TResolveDisplay): TResolveGroup[] {
  if (groupBy === "status") return groupsOf(rows, REQUEST_STATUSES, ({ od }) => od.status.standard);
  if (groupBy === "type") return groupsOf(rows, idsByName(rows.map(({ od }) => od.type)), ({ od }) => od.type.id);
  if (groupBy === "priority") return groupsOf(rows, PRIORITIES, ({ priority }) => priority ?? "none");
  const departments = idsByName(rows.map(({ od }) => od.department));
  return groupsOf(rows, ["mine", ...departments], ({ od }) => (od.group === "mine" ? "mine" : od.department.id));
}
