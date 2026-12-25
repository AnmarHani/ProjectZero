// SPDX-License-Identifier: AGPL-3.0-only

import { subjectOf } from "./editor/spec";
import type { TCardSpec } from "./types";

export type TGood = NonNullable<TCardSpec["good"]>;

const UP = new Set(["completed_items", "met_targets", "rating_score", "rated_requests"]);
const DOWN = new Set([
  "overdue_items",
  "time_to_complete_hours",
  "age_days",
  "time_to_resolve_hours",
  "time_to_open_hours",
  "waiting_hours",
  "approval_elapsed_hours",
  "approval_wait_hours",
  "late_steps",
  "hours_over_target",
]);
const COUNTS: Partial<Record<ReturnType<typeof subjectOf>, TGood>> = {
  finished_tasks: "up",
  resolved_requests: "up",
  late_tasks: "down",
  blocked_tasks: "down",
};

/** Which change of a number is good news. Of most it is neither: more new requests are not better or worse. */
export function goodOf(spec: TCardSpec): TGood {
  if (spec.good) return spec.good;
  const [measure, second] = spec.measures ?? [];
  if (!measure || second) return "neither";
  if (measure.fn === "count") return COUNTS[subjectOf(spec)] ?? "neither";
  return UP.has(measure.key) ? "up" : DOWN.has(measure.key) ? "down" : "neither";
}
