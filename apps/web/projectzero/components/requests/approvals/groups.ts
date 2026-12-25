// SPDX-License-Identifier: AGPL-3.0-only

import { sortBy } from "lodash-es";
import type { TApprovalRow } from "../types";

/** The approver on leave in whose place the reader decides, or nobody. */
export type TAbsent = TApprovalRow["pz"]["assignment"]["for"];

type TGroup = { key: string; absent: TAbsent; rows: TApprovalRow[] };

/** What waits for the reader, and then what waits for each of those they stand in for. In what was decided the
 * order is that of time, whoever it was for. */
export function groupsOf(which: "waiting" | "decided", rows: TApprovalRow[]): TGroup[] {
  if (which === "decided") return [{ key: "", absent: null, rows }];
  const groups = new Map<string, TGroup>();
  for (const row of rows) {
    const absent = row.pz.assignment.for;
    const key = absent?.id ?? "";
    const group = groups.get(key) ?? { key, absent, rows: [] };
    group.rows.push(row);
    groups.set(key, group);
  }
  return sortBy([...groups.values()], ({ key }) => !!key);
}
