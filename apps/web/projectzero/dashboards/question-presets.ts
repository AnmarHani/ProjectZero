// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { isEqual, pick } from "lodash-es";
import type { TSource } from "./editor/spec";
import { emptySpec } from "./editor/spec";
import type { TCardKind, TCardSpec } from "./types";

export type TWidgetDraft = { title: string; spec: TCardSpec };
/** Keep a suggested question only while the calculation still answers it. Explicit titles always win. */
export function suggestedTitle(draft: TWidgetDraft | undefined, current: TCardSpec) {
  if (!draft) return "";
  const meaning = ["source", "filters", "measures", "combine", "group_by", "date_key"];
  return isEqual(pick(draft.spec, meaning), pick(current, meaning)) ? draft.title : "";
}

type Preset = { kind: TCardKind; spec: TCardSpec };
const unfinished = { state_group__in: "backlog,unstarted,started,blocked" };
const activeRequests = { status__in: "open,in_progress" };

function preset(kind: TCardKind, source: TSource, settings: TCardSpec): Preset {
  return { kind, spec: { ...emptySpec(kind, source), ...settings } };
}

export const questions = {
  unassigned: preset("task_list", "work_items", {
    filters: { and: [unfinished, { assignee_id__isnull: true }] },
    columns: ["ref", "name", "place", "due"],
  }),
  deadlines: preset("task_list", "work_items", {
    filters: { and: [unfinished, { target_date__relative: "next:6:d" }] },
    columns: ["ref", "name", "assignees", "due"],
  }),
  availability: preset("table", "availability", {}),
  service_deadlines: preset("bar", "service_targets", {
    group_by: { key: "target_kind", bucket: null },
    filters: { target_state__in: "at_risk,late" },
  }),
  on_time: preset("progress", "service_targets", {
    filters: { target_state__in: "met,missed" },
    measures: [{ fn: "sum", key: "met_targets" }, { fn: "count" }],
    combine: "divide",
    target: null,
  }),
  response_rate: preset("progress", "request_ratings", {
    measures: [{ fn: "sum", key: "rated_requests" }, { fn: "count" }],
    combine: "divide",
    target: null,
  }),
  satisfaction: preset("number", "request_ratings", {}),
  project_budgets: preset("table", "project_budgets", {}),
  portfolio: preset("table", "work_items", {
    filters: { state_group__in: "backlog,unstarted,started,blocked,completed" },
    group_by: { key: "project_id", bucket: null },
    measures: [{ fn: "count" }, { fn: "sum", key: "completed_items" }],
  }),
  workload: preset("table", "work_items", {
    filters: unfinished,
    group_by: { key: "assignees__id", bucket: null },
    measures: [{ fn: "count" }, { fn: "sum", key: "overdue_items" }],
  }),
  due_week: preset("bar", "work_items", {
    filters: unfinished,
    group_by: { key: "target_date", bucket: "week" },
  }),
  cycle_history: preset("line", "cycle_history", {
    filters: { snapshot_day__relative: "past:29:d" },
  }),
  status_history: preset("bar", "status_history", {}),
  weekly: preset("line", "work_items", {
    group_by: { key: "completed_at", bucket: "week" },
    filters: { state_group__in: "completed" },
  }),
  resolution: preset("number", "requests", {
    measures: [{ fn: "median", key: "time_to_resolve_hours" }],
    filters: { status__in: "resolved,closed" },
  }),
  priority: preset("pie", "requests", {
    display: "battery",
    group_by: { key: "priority", bucket: null },
    filters: activeRequests,
  }),
  my_approvals: preset("number", "pending_approvals", {}),
  approvals: preset("bar", "requests", {
    display: "ranked",
    group_by: { key: "department", bucket: null },
    filters: { status__in: "waiting_for_approval" },
    measures: [{ fn: "avg", key: "approval_wait_hours" }],
  }),
  approval_queue: preset("task_list", "approval_steps", {
    filters: { approval_state: "active" },
    columns: ["ref", "name", "status", "due"],
  }),
  approval_deadlines: preset("table", "approval_steps", {
    group_by: { key: "approval_target_state", bucket: null },
    filters: { approval_target_state__in: "at_risk,late" },
  }),
  approval_outcomes: preset("table", "approval_steps", {
    group_by: { key: "approval_target_state", bucket: null },
    filters: { approval_target_state__in: "met,missed" },
  }),
  completed_approvals: preset("bar", "requests", {
    display: "ranked",
    group_by: { key: "type", bucket: null },
    measures: [{ fn: "median", key: "approved_hours" }],
  }),
  waiting: preset("task_list", "requests", {
    filters: { status__in: "waiting_for_requester" },
    sort: "oldest",
    columns: ["ref", "name", "place", "assignees"],
  }),
  logged: preset("bar", "work_items", {
    display: "ranked",
    group_by: { key: "project_id", bucket: null },
    measures: [{ fn: "sum", key: "logged_hours" }],
  }),
  mine: preset("task_list", "work_items", {
    filters: { and: [unfinished, { assignee_id__in: "@me" }] },
  }),
  incoming: preset("line", "requests", {
    group_by: { key: "submitted_at", bucket: "week" },
    filters: { submitted_at__relative: "past:3:m" },
  }),
  work_by_state: preset("pie", "work_items", {
    group_by: { key: "state__group", bucket: null },
    display: "battery",
  }),
} satisfies Record<string, Preset>;

export const questionKeys = Object.keys(questions) as (keyof typeof questions)[];

function normalized(value: string) {
  return value.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
}

export function matchesQuestion(query: string, ...fields: string[]) {
  const haystack = normalized(fields.join(" "));
  return normalized(query)
    .trim()
    .split(/\s+/)
    .every((word) => haystack.includes(word));
}
