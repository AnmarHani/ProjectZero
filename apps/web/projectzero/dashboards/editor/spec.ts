// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { isEqual } from "lodash-es";
import ar from "@/projectzero/i18n/ar/dashboards.json";
import en from "@/projectzero/i18n/en/dashboards.json";
import { displayFor } from "../chart-display";
import type { TCardKind, TCardSpec, TFilterTree, TMeasure, TTaskColumn } from "../types";

export type TSource = NonNullable<TCardSpec["source"]>;
export type TMeasureFn = TMeasure["fn"];
export type TCombineOp = NonNullable<TCardSpec["combine"]>;
export type TBucket = NonNullable<NonNullable<TCardSpec["group_by"]>["bucket"]>;
export type TSort = NonNullable<TCardSpec["sort"]>;

export const KINDS: readonly TCardKind[] = [
  "number",
  "bar",
  "line",
  "pie",
  "table",
  "task_list",
  "calendar",
  "progress",
  "goal",
  "timeline",
  "workload",
  "text",
];
export const SOURCES: readonly TSource[] = [
  "work_items",
  "requests",
  "pending_approvals",
  "approval_steps",
  "service_targets",
  "request_ratings",
  "time_entries",
  "project_budgets",
  "availability",
  "cycle_history",
  "status_history",
  "meetings",
  "form_answers",
];
/** These have no list and no calendar. */
const ONLY_FIGURES = new Set<TSource>([
  "project_budgets",
  "availability",
  "service_targets",
  "request_ratings",
  "form_answers",
]);
const LIST_SOURCES: readonly TSource[] = ["work_items", "requests", "approval_steps"];
export function sourcesFor(kind: TCardKind): readonly TSource[] {
  if (kind === "timeline") return ["work_items"];
  if (kind === "workload") return ["work_items", "time_entries"];
  if (kind === "task_list") return LIST_SOURCES;
  if (kind === "calendar") return SOURCES.filter((s) => !ONLY_FIGURES.has(s));
  if (kind === "line") return SOURCES.filter((s) => s !== "availability");
  return SOURCES;
}

export const supportsCustomKeys = (source: TSource) => source === "work_items" || source === "requests";

export const FUNCTIONS: readonly TMeasureFn[] = ["count", "sum", "avg", "median", "min", "max"];
export const COMBINE: readonly TCombineOp[] = ["divide", "subtract", "add", "multiply"];
export const BUCKETS: readonly TBucket[] = ["day", "week", "month", "quarter", "year"];
export const SORTS: readonly TSort[] = ["value_desc", "value_asc", "label"];
export const LIST_SORTS: readonly TSort[] = ["due", "newest", "oldest"];
export const LIST_COLUMNS: readonly TTaskColumn[] = ["ref", "name", "place", "status", "assignees", "due"];
export const LONGEST_TEXT = 5_000;
export const LONGEST_TREE = 20_000;

export const CUSTOM_KEY_RE = /^customproperty_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

/** Built-in keys of each source, kept identical to `apps/api/projectzero/ins/spec.py`. */
export const BUILTIN_GROUPS: Record<TSource, readonly string[]> = {
  pending_approvals: ["department"],
  approval_steps: [
    "department",
    "approval_state",
    "approval_target_state",
    "approval_step_name",
    "approver",
    "approver_department",
  ],
  meetings: ["meeting_origin"],
  cycle_history: ["cycle_id", "project_id"],
  status_history: ["state_id", "project_id"],
  time_entries: ["user_id", "project_id", "client"],
  project_budgets: ["project_id", "client"],
  availability: ["calendar_id"],
  service_targets: ["department", "target_kind", "target_state"],
  request_ratings: ["department", "rating"],
  form_answers: ["form"],
  work_items: [
    "state_id",
    "state__group",
    "priority",
    "project_id",
    "assignees__id",
    "labels__id",
    "created_by",
    "cycle_id",
    "issue_module__module_id",
    "type_id",
    "client",
  ],
  requests: ["department", "type", "status", "requester", "priority", "assignees__id", "approval_outcome", "team"],
};

export const BUILTIN_DATES: Record<TSource, readonly string[]> = {
  pending_approvals: ["waiting_since"],
  approval_steps: ["waiting_since", "approval_decided_at", "approval_due_at"],
  meetings: ["starts_at"],
  cycle_history: ["snapshot_day"],
  status_history: ["entered_at"],
  time_entries: ["entry_date"],
  project_budgets: ["budget_updated_at"],
  availability: [],
  service_targets: ["target_start", "target_due", "target_completed"],
  request_ratings: ["resolved_at"],
  form_answers: ["answered_on"],
  work_items: ["created_at", "completed_at", "start_date", "target_date"],
  requests: ["submitted_at", "opened_at", "resolved_at", "closed_at"],
};

export const BUILTIN_MEASURES: Record<TSource, readonly string[]> = {
  pending_approvals: ["waiting_hours"],
  approval_steps: ["approval_elapsed_hours", "late_steps"],
  meetings: ["meeting_hours"],
  cycle_history: ["completed_days"],
  status_history: ["status_hours"],
  time_entries: ["logged_hours"],
  project_budgets: ["budget_amount", "spent_amount", "expense_amount", "unpriced_entries"],
  availability: ["free_hours", "booked_hours", "open_assignments"],
  service_targets: ["target_minutes", "met_targets", "hours_over_target"],
  request_ratings: ["rating_score", "rated_requests"],
  form_answers: ["answer_score", "fill_minutes"],
  work_items: [
    "time_to_complete_hours",
    "age_days",
    "logged_hours",
    "time_entries",
    "estimate_points",
    "estimated_hours",
    "completed_items",
    "overdue_items",
  ],
  requests: [
    "time_to_resolve_hours",
    "time_to_open_hours",
    "approval_wait_hours",
    "approved_hours",
    "approval_hours",
    "step_late",
  ],
};

export const DEFAULT_CARD_SIZE: Record<TCardKind, { w: number; h: number }> = {
  number: { w: 3, h: 1 },
  progress: { w: 3, h: 1 },
  goal: { w: 3, h: 1 },
  calendar: { w: 6, h: 5 },
  task_list: { w: 6, h: 3 },
  text: { w: 6, h: 2 },
  bar: { w: 6, h: 3 },
  line: { w: 6, h: 3 },
  pie: { w: 4, h: 3 },
  table: { w: 6, h: 3 },
  timeline: { w: 8, h: 3 },
  workload: { w: 12, h: 3 },
};
/** A figure needs one row. Whatever has a chart or a list in it needs two. */
export const minSize = (kind: TCardKind | "group") => ({
  w: 2,
  h: kind === "number" || kind === "progress" || kind === "goal" ? 1 : 2,
});
/** The fewest and the most weeks, as `spec.py` has them. */
export const WEEKS = { timeline: [4, 52, 12], workload: [1, 12, 4] } as const;

const GROUPED_KINDS = new Set<TCardKind>(["bar", "line", "pie", "table"]);
const defaultGroupKey = (source: TSource) => (source === "work_items" ? "state__group" : BUILTIN_GROUPS[source][0]);
const defaultDateKey = (source: TSource) => BUILTIN_DATES[source][0];
const defaultMeasures = (source: TSource, kind: TCardKind): TMeasure[] => {
  if (source === "request_ratings") return [{ fn: "avg", key: "rating_score" }];
  if (source === "availability") {
    const free: TMeasure = { fn: "sum", key: "free_hours" };
    return kind === "table" ? [free, { fn: "sum", key: "open_assignments" }] : [free];
  }
  if (source === "project_budgets") {
    const budget: TMeasure = { fn: "sum", key: "budget_amount" };
    return kind === "table" || kind === "bar" ? [budget, { fn: "sum", key: "spent_amount" }] : [budget];
  }
  if (source === "time_entries") return [{ fn: "sum", key: "logged_hours" }];
  if (source === "status_history") return [{ fn: "sum", key: "status_hours" }];
  if (source === "cycle_history" && ["line", "bar", "table"].includes(kind))
    return [{ fn: "count" }, { fn: "sum", key: "completed_days" }];
  return [{ fn: "count" }];
};
const textsOf = (locale: string) => (locale === "ar" ? ar : en);

/** What a workload can add up: hours of the time entries, or the number or the estimates of the tasks. */
export const loadsFor = (source: TSource): TMeasure[] =>
  source === "time_entries"
    ? [{ fn: "sum", key: "logged_hours" }]
    : [{ fn: "count" }, { fn: "sum", key: "estimated_hours" }, { fn: "sum", key: "estimate_points" }];
const canLoad = (source: TSource, measure: TMeasure) =>
  loadsFor(source).some((each) => isEqual(each, measure)) ||
  (source === "work_items" && measure.fn === "sum" && CUSTOM_KEY_RE.test(measure.key));
const isWhole = (value: number | undefined, fewest: number, most: number) =>
  value !== undefined && Number.isInteger(value) && value >= fewest && value <= most;

export type TSpecProblem = { path: string; code: string };

export type TDescribeLabels = {
  locale?: string;
  /** The name of a field that people made. */
  field?: (key: string) => string;
};

/** A valid starting spec for `kind` and `source`. */
export function emptySpec(kind: TCardKind, source: TSource = "work_items"): TCardSpec {
  if (kind === "text") return { text: "" };
  if (["task_list", "calendar", "timeline", "workload"].includes(kind)) return changeKind({ source }, kind);
  if (!sourcesFor(kind).includes(source)) source = "work_items";
  const isGrouped = GROUPED_KINDS.has(kind);
  return {
    source,
    ...(source === "project_budgets" && { currency: "USD" }),
    measures: defaultMeasures(source, kind),
    combine: null,
    group_by: isGrouped
      ? kind === "line"
        ? { key: defaultDateKey(source), bucket: source === "cycle_history" ? "day" : "week" }
        : { key: defaultGroupKey(source), bucket: null }
      : null,
    filters: {},
    sort: kind === "line" ? "label" : "value_desc",
    target: kind === "progress" || kind === "goal" ? 100 : null,
  };
}

/** Keeps everything the target kind allows and drops the rest, so every transition stays valid. */
export function changeKind(spec: TCardSpec, kind: TCardKind): TCardSpec {
  if (kind === "text") return { text: spec.text ?? "" };
  const source: TSource = spec.source && sourcesFor(kind).includes(spec.source) ? spec.source : "work_items";
  const filters = source === spec.source ? (spec.filters ?? {}) : {};
  if (kind === "task_list")
    return {
      source,
      filters,
      limit: spec.limit ?? 10,
      columns: spec.columns ?? ["ref", "name", "status", "due"],
      sort: spec.sort && LIST_SORTS.includes(spec.sort) ? spec.sort : "due",
    };
  if (kind === "calendar")
    return {
      source,
      filters,
      date_key:
        spec.date_key &&
        (BUILTIN_DATES[source].includes(spec.date_key) ||
          (supportsCustomKeys(source) && CUSTOM_KEY_RE.test(spec.date_key)))
          ? spec.date_key
          : source === "work_items"
            ? "target_date"
            : defaultDateKey(source),
    };
  if (kind === "timeline")
    return { source, filters, show: spec.show ?? "projects", weeks: WEEKS.timeline[2], limit: spec.limit ?? 12 };
  if (kind === "workload") {
    const [measure] = spec.measures ?? [];
    return {
      source,
      filters,
      weeks: WEEKS.workload[2],
      measures: [measure && canLoad(source, measure) ? measure : loadsFor(source)[0]],
      per_day: spec.per_day ?? 2,
    };
  }
  if (spec.source && source !== spec.source) return emptySpec(kind, source);
  const baseMeasures: TMeasure[] = spec.measures?.length ? spec.measures : defaultMeasures(source, kind);
  const maxMeasures = kind === "pie" || kind === "goal" ? 1 : 2;
  const measures = baseMeasures
    .slice(0, maxMeasures)
    .map((measure): TMeasure => (measure.fn === "count" ? { fn: "count" } : { fn: measure.fn, key: measure.key }));

  let combine: TCardSpec["combine"] = null;
  if (measures.length === 2) {
    if (spec.combine && COMBINE.includes(spec.combine)) combine = spec.combine;
    else if (kind === "progress") combine = "divide";
  }

  let group_by: TCardSpec["group_by"] = null;
  if (GROUPED_KINDS.has(kind)) {
    if (spec.group_by?.key) {
      group_by = { key: spec.group_by.key, bucket: spec.group_by.bucket ?? null };
    } else {
      group_by =
        kind === "line"
          ? { key: defaultDateKey(source), bucket: source === "cycle_history" ? "day" : "week" }
          : { key: defaultGroupKey(source), bucket: null };
    }
  }

  let target: number | null = null;
  if ((kind === "progress" || kind === "goal") && measures.length === 1) {
    target =
      typeof spec.target === "number" && Number.isFinite(spec.target) && (kind !== "goal" || spec.target > 0)
        ? spec.target
        : 100;
  }

  const display = displayFor(kind, spec);
  const sort: TSort = kind === "line" ? "label" : spec.sort && SORTS.includes(spec.sort) ? spec.sort : "value_desc";

  return {
    source,
    ...(source === "project_budgets" && { currency: spec.currency }),
    measures,
    ...(kind === "number" && spec.compare && { compare: spec.compare }),
    ...(kind === "number" && spec.good && { good: spec.good }),
    ...(source === spec.source && spec.period !== undefined && { period: spec.period }),
    combine,
    group_by,
    filters: spec.filters && typeof spec.filters === "object" && !Array.isArray(spec.filters) ? spec.filters : {},
    sort,
    target,
    ...(display && { display }),
  };
}

/** Strips keys that `spec.py` rejects so only clean card payloads reach the server. */
export function serializeSpec(kind: TCardKind, spec: TCardSpec): TCardSpec {
  if (kind === "text") return { text: spec.text ?? "" };
  const data = { source: spec.source, filters: spec.filters ?? {} };
  if (kind === "task_list") return { ...data, columns: spec.columns, limit: spec.limit, sort: spec.sort };
  if (kind === "calendar") return { ...data, date_key: spec.date_key };
  if (kind === "timeline") return { ...data, show: spec.show, weeks: spec.weeks, limit: spec.limit };
  if (kind === "workload")
    return {
      ...data,
      weeks: spec.weeks,
      measures: spec.measures,
      ...(spec.measures?.[0]?.fn === "count" && { per_day: spec.per_day }),
    };
  const display = displayFor(kind, spec);
  // Kind changes set defaults. A cleared input must still fail validation at save time.
  return {
    source: spec.source,
    ...(spec.source === "project_budgets" && { currency: spec.currency }),
    measures: (spec.measures ?? []).map((measure) =>
      measure.fn === "count" ? { fn: "count" } : { fn: measure.fn, key: measure.key }
    ),
    ...(kind === "number" && spec.compare && { compare: spec.compare }),
    ...(kind === "number" && spec.good && { good: spec.good }),
    ...(spec.period !== undefined && { period: spec.period }),
    combine: spec.combine ?? null,
    group_by: spec.group_by ? { key: spec.group_by.key, bucket: spec.group_by.bucket ?? null } : null,
    filters: spec.filters ?? {},
    sort: spec.sort,
    target: spec.target ?? null,
    ...(display && { display }),
  };
}

/** Client-side mirror of `apps/api/projectzero/ins/spec.py:check`, returning `{ path, code }` pairs for inline errors. */
export function problems(
  kind: TCardKind,
  spec: TCardSpec,
  options?: { customDateKeys?: ReadonlySet<string> }
): TSpecProblem[] {
  const found: TSpecProblem[] = [];
  if (!KINDS.includes(kind)) {
    found.push({ path: "kind", code: "invalid_choice" });
    return found;
  }

  if (spec.display !== undefined && spec.display !== displayFor(kind, spec))
    found.push({ path: "spec.display", code: "invalid_choice" });

  if (kind === "text") {
    if (spec.text === undefined || spec.text === null) found.push({ path: "spec.text", code: "required" });
    else if (typeof spec.text !== "string") found.push({ path: "spec.text", code: "invalid" });
    else if (spec.text.length > LONGEST_TEXT) found.push({ path: "spec.text", code: "max_length" });
    return found;
  }

  const { source } = spec;
  if (!source) {
    found.push({ path: "spec.source", code: "required" });
    return found;
  }
  if (!sourcesFor(kind).includes(source)) {
    found.push({ path: "spec.source", code: "invalid_choice" });
    return found;
  }

  if (source === "project_budgets" && !/^[A-Z]{3}$/.test(spec.currency ?? ""))
    found.push({ path: "spec.currency", code: "invalid" });
  if (
    spec.compare !== undefined &&
    (kind !== "number" ||
      source === "project_budgets" ||
      source === "request_ratings" ||
      !spec.compare ||
      ![7, 30, 90].includes(spec.compare.days) ||
      !BUILTIN_DATES[source].includes(spec.compare.date_key))
  ) {
    found.push({ path: "spec.compare", code: "invalid_choice" });
  }
  if (spec.filters !== undefined && spec.filters !== null) {
    if (typeof spec.filters !== "object" || Array.isArray(spec.filters)) {
      found.push({ path: "spec.filters", code: "invalid" });
    } else if (JSON.stringify(spec.filters).length > LONGEST_TREE) {
      found.push({ path: "spec.filters", code: "max_length" });
    }
  }

  if (kind === "task_list") {
    if (!spec.limit || !Number.isInteger(spec.limit) || spec.limit < 5 || spec.limit > 50)
      found.push({ path: "spec.limit", code: "list_limit" });
    if (!spec.sort || !LIST_SORTS.includes(spec.sort)) found.push({ path: "spec.sort", code: "invalid_choice" });
    if (
      !Array.isArray(spec.columns) ||
      !spec.columns.length ||
      new Set(spec.columns).size !== spec.columns.length ||
      spec.columns.some((column) => !LIST_COLUMNS.includes(column))
    )
      found.push({ path: "spec.columns", code: "list_columns" });
    return found;
  }
  if (kind === "calendar") {
    const date = spec.date_key;
    if (
      !date ||
      (!BUILTIN_DATES[source].includes(date) &&
        !(
          supportsCustomKeys(source) &&
          CUSTOM_KEY_RE.test(date) &&
          (!options?.customDateKeys || options.customDateKeys.has(date))
        ))
    )
      found.push({ path: "spec.date_key", code: "unknown_field" });
    return found;
  }

  if (kind === "timeline" || kind === "workload") {
    const [fewest, most] = WEEKS[kind];
    if (!isWhole(spec.weeks, fewest, most)) found.push({ path: "spec.weeks", code: "invalid" });
    if (kind === "timeline" && !isWhole(spec.limit, 5, 50)) found.push({ path: "spec.limit", code: "list_limit" });
    const [measure] = spec.measures ?? [];
    if (kind === "workload" && !(measure && canLoad(source, measure)))
      found.push({ path: "spec.measures.0", code: "unknown_field" });
    if (kind === "workload" && measure?.fn === "count" && !isWhole(spec.per_day, 1, 20))
      found.push({ path: "spec.per_day", code: "invalid" });
    return found;
  }

  const builtinMeasures = new Set(BUILTIN_MEASURES[source]);
  const builtinGroups = new Set(BUILTIN_GROUPS[source]);
  const builtinDates = new Set(BUILTIN_DATES[source]);

  if (spec.measures === undefined || spec.measures === null) {
    found.push({ path: "spec.measures", code: "required" });
  } else if (!Array.isArray(spec.measures)) {
    found.push({ path: "spec.measures", code: "invalid" });
  } else {
    const maxMeasures = kind === "pie" || kind === "goal" ? 1 : 2;
    if (spec.measures.length < 1 || spec.measures.length > maxMeasures) {
      found.push({ path: "spec.measures", code: "measure_count" });
    }
    spec.measures.forEach((measure, index) => {
      const path = `spec.measures.${index}`;
      if (!measure || typeof measure !== "object") {
        found.push({ path, code: "invalid" });
        return;
      }
      if (!measure.fn) {
        found.push({ path: `${path}.fn`, code: "required" });
        return;
      }
      if (!FUNCTIONS.includes(measure.fn)) {
        found.push({ path: `${path}.fn`, code: "invalid_choice" });
        return;
      }
      const key = "key" in measure ? measure.key : undefined;
      if (measure.fn === "count") {
        if (key !== undefined && key !== null) found.push({ path: `${path}.key`, code: "unknown_key" });
        return;
      }
      if (!key) {
        found.push({ path: `${path}.key`, code: "required" });
      } else if (
        typeof key !== "string" ||
        ((!supportsCustomKeys(source) || !CUSTOM_KEY_RE.test(key)) && !builtinMeasures.has(key))
      ) {
        found.push({ path: `${path}.key`, code: "unknown_field" });
      }
    });
  }

  const measureCount = Array.isArray(spec.measures) ? spec.measures.length : 0;

  if (spec.combine !== undefined && spec.combine !== null) {
    if (!COMBINE.includes(spec.combine)) found.push({ path: "spec.combine", code: "invalid_choice" });
    else if (measureCount === 1) found.push({ path: "spec.combine", code: "combine_needs_two" });
  }

  const groupBy = spec.group_by;
  if (kind === "number" || kind === "progress" || kind === "goal") {
    if (groupBy) found.push({ path: "spec.group_by", code: "not_for_kind" });
  } else if (!groupBy) {
    found.push({ path: "spec.group_by", code: "required" });
  } else if (!groupBy.key) {
    found.push({ path: "spec.group_by.key", code: "required" });
  } else {
    const isCustom = supportsCustomKeys(source) && CUSTOM_KEY_RE.test(groupBy.key);
    if (!isCustom && !builtinGroups.has(groupBy.key) && !builtinDates.has(groupBy.key)) {
      found.push({ path: "spec.group_by.key", code: "unknown_field" });
    }
    const bucket = groupBy.bucket ?? null;
    if (bucket !== null && !BUCKETS.includes(bucket)) {
      found.push({ path: "spec.group_by.bucket", code: "invalid_choice" });
    } else if (!isCustom || options?.customDateKeys) {
      const isDate = isCustom ? !!options?.customDateKeys?.has(groupBy.key) : builtinDates.has(groupBy.key);
      if (isDate && bucket === null) found.push({ path: "spec.group_by.bucket", code: "bucket_required" });
      else if (!isDate && bucket !== null) found.push({ path: "spec.group_by.bucket", code: "not_a_date" });
    }
  }

  const hasTarget = spec.target !== undefined && spec.target !== null;
  if (hasTarget && (typeof spec.target !== "number" || !Number.isFinite(spec.target))) {
    found.push({ path: "spec.target", code: "invalid" });
  } else if (hasTarget && kind !== "progress" && kind !== "goal") {
    found.push({ path: "spec.target", code: "not_for_kind" });
  }
  if (kind === "goal" && (spec.target == null || spec.target <= 0)) {
    found.push({ path: "spec.target", code: "goal_target" });
  }
  if (kind === "progress" && (measureCount === 2) === hasTarget) {
    found.push({ path: "spec.target", code: "progress_needs_target" });
  }

  if (spec.sort !== undefined && spec.sort !== null && !SORTS.includes(spec.sort)) {
    found.push({ path: "spec.sort", code: "invalid_choice" });
  }

  return found;
}

const fill = (template: string, vars: Record<string, string>) =>
  template.replace(/\{(\w+)\}/g, (match, name: string) => vars[name] ?? match);

/** Whether the spec carries any card-level filter condition of its own. */
export const hasOwnFilters = (spec: TCardSpec | undefined | null): boolean =>
  !!spec?.filters &&
  typeof spec.filters === "object" &&
  !Array.isArray(spec.filters) &&
  Object.keys(spec.filters).length > 0;

const OPEN = new Set(["backlog", "unstarted", "started", "blocked"]);

/** The conditions that all of a card's items meet, one for each field, such as `state_group__in: "completed"`. */
function plainConditions(filters: TFilterTree | undefined): Map<string, string> {
  const found = new Map<string, string>();
  const read = (node: unknown) => {
    if (!node || typeof node !== "object") return;
    for (const [key, value] of Object.entries(node)) {
      if (key === "and" && Array.isArray(value)) value.forEach(read);
      else if (typeof value === "string") found.set(key, value);
    }
  };
  read(filters);
  return found;
}

/** What is counted, as a person says it: "open tasks", not "work items with a state group of four". */
export function subjectOf(spec: TCardSpec): keyof typeof en.titles.count {
  const source = spec.source ?? "work_items";
  const date = spec.group_by?.bucket ? spec.group_by.key : (spec.compare?.date_key ?? spec.period);
  const conditions = plainConditions(spec.filters);
  if (source === "work_items") {
    const states = (conditions.get("state_group__in") ?? "").split(",").filter(Boolean);
    if (states.length === 1 && states[0] === "completed") return "finished_tasks";
    if (states.length === 1 && states[0] === "blocked") return "blocked_tasks";
    if (conditions.get("target_date__relative") === "before_today") return "late_tasks";
    if (spec.group_by?.key === "target_date") return "due_tasks";
    if (states.length > 1 && states.every((state) => OPEN.has(state))) return "open_tasks";
    if (date === "completed_at") return "finished_tasks";
    return date === "created_at" ? "new_tasks" : "work_items";
  }
  if (source === "requests") {
    if (/^(open|in_progress|waiting_for_requester)(,|$)/.test(conditions.get("status__in") ?? ""))
      return "open_requests";
    if (date === "resolved_at") return "resolved_requests";
    return date === "submitted_at" ? "new_requests" : "requests";
  }
  return source;
}

/** The title of a card that has none of its own, and what a screen reader says of it: "Open tasks by status". */
export function describe(spec: TCardSpec, labels: TDescribeLabels = {}, locale?: string): string {
  const lang = locale ?? labels.locale ?? "en";
  const texts = textsOf(lang);
  const words = texts.titles;
  const keys = texts.editor.keys as Record<string, string>;

  if (typeof spec.text === "string" && !spec.source && !spec.measures?.length) {
    const firstLine = spec.text.trim().split("\n")[0]?.trim();
    return firstLine || texts.card.kind.text;
  }

  // The unit is beside the number. A name that a person gave to a field is kept as it is.
  const field = (key: string, isFirst: boolean) => {
    const own = keys[key]?.replace(/ \([^)]*\)$/, "");
    if (!own) return labels.field?.(key) || texts.filters.unavailable_field;
    return lang === "ar" || isFirst ? own : own.charAt(0).toLowerCase() + own.slice(1);
  };
  const subject = words.count[subjectOf(spec)];
  if (spec.columns) return subject;
  if (spec.show) return words[spec.show];
  if (spec.weeks) return spec.source === "time_entries" ? words.logged : words.workload;
  if (spec.date_key) return fill(texts.widgets.calendar_title, { date: field(spec.date_key, false) });

  const [first, second] = (spec.measures ?? [{ fn: "count" }]).map((measure, index) => {
    if (measure.fn === "count")
      return index && lang !== "ar" ? subject.charAt(0).toLowerCase() + subject.slice(1) : subject;
    if (!measure.key) return texts.editor.fn[measure.fn];
    if (measure.fn === "sum") return field(measure.key, !index);
    const text = fill(words.fn[measure.fn], { field: field(measure.key, false) });
    return index && lang !== "ar" ? text.charAt(0).toLowerCase() + text.slice(1) : text;
  });
  let value = first ?? subject;
  if (second !== undefined)
    value = fill(spec.combine ? words.combine[spec.combine] : words.pair, { first: value, second });
  if (spec.source === "project_budgets" && spec.currency) value += ` (${spec.currency})`;
  if (!spec.group_by?.key) return value;
  return spec.group_by.bucket
    ? fill(words.each[spec.group_by.bucket], { value })
    : fill(words.by, {
        value,
        group: (words.group as Record<string, string>)[spec.group_by.key] ?? field(spec.group_by.key, false),
      });
}
