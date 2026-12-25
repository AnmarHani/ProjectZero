// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssuePriorities, TStateGroups } from "@plane/types";
import type { TApprovalRow, TRequestStatus } from "@/projectzero/components/requests/types";
import type { TName } from "@/projectzero/services/me.service";

/** The filter tree of the filter bar. Only the server reads it. */
export type TFilterTree = Record<string, unknown>;

export type TCardKind =
  | "number"
  | "bar"
  | "line"
  | "pie"
  | "table"
  | "progress"
  | "text"
  | "task_list"
  | "calendar"
  | "goal"
  | "timeline"
  | "workload";
export type TTaskColumn = "ref" | "name" | "place" | "status" | "assignees" | "due";
export type TTaskRow = Omit<TDrillItem, "assignees"> & {
  ref: string;
  place: string;
  status: string;
  assignees: string[];
  due: string | null;
};

export type TMeasure = { fn: "count" } | { fn: "sum" | "avg" | "median" | "min" | "max"; key: string };

export type TCardSpec = {
  source?:
    | "work_items"
    | "requests"
    | "pending_approvals"
    | "approval_steps"
    | "time_entries"
    | "meetings"
    | "cycle_history"
    | "status_history"
    | "project_budgets"
    | "availability"
    | "service_targets"
    | "request_ratings"
    | "form_answers";
  currency?: string;
  measures?: TMeasure[];
  compare?: { date_key: string; days: 7 | 30 | 90 };
  combine?: null | "divide" | "subtract" | "add" | "multiply";
  group_by?: null | { key: string; bucket: null | "day" | "week" | "month" | "quarter" | "year" };
  filters?: TFilterTree;
  sort?: "value_desc" | "value_asc" | "label" | "due" | "newest" | "oldest";
  display?: "ranked" | "pie" | "battery";
  date_key?: string;
  columns?: TTaskColumn[];
  limit?: number;
  target?: number | null;
  /** Of a text card only: plain text, never HTML. */
  text?: string;
  members?: string[];
  /** The date by which it follows the period above the dashboard, or "" for a widget that never does. */
  period?: string;
  /** Which change of a number is good news. Without it, what is counted decides. */
  good?: "up" | "down" | "neither";
  /** Of a timeline and a workload. */
  weeks?: number;
  show?: "projects" | "tasks";
  /** Of a workload that counts tasks: how many a person can do on a working day. */
  per_day?: number;
};

export type TCardLayout = { x: number; y: number; w: number; h: number };

export type TCard = {
  id: string;
  kind: TCardKind | "group";
  title: string;
  spec: TCardSpec;
  layout: TCardLayout;
  /** Grows with every change of `kind` or `spec`. */
  version: number;
};

export type TDashboardEntry = {
  kind: "person" | "team" | "department" | "everyone";
  id?: string | null;
  label: string;
};

/** A dashboard as the list has it. */
export type TDashboardRow = {
  id: string;
  name: TName;
  project: { id: string; label: string } | null;
  source_projects?: { id: string; label: string }[];
  ready_made: string | null;
  owner: { id: string; display_name: string } | null;
  /** Filled only for who can change the dashboard. */
  sharing: { view: TDashboardEntry[]; edit: TDashboardEntry[] };
  is_mine: boolean;
  can_edit: boolean;
  can_publish?: boolean;
  is_shared: boolean;
  owner_gone: boolean;
  updated_at: string;
  version: number;
  card_count: number;
  /** What the dashboard is for, in one line. */
  description?: string;
  is_pinned?: boolean;
  /** Only of a ready-made dashboard: the question it answers, and where it stands among them. */
  question?: string;
  group?: TQuestionGroup;
  /** Which widgets stand where, for its small picture. Never a number. */
  drawing?: TDrawnCard[];
};

export type TQuestionGroup = "my_work" | "projects" | "team" | "requests" | "time_and_money";

export type TDrawnCard = {
  kind: TCard["kind"];
  display?: TCardSpec["display"] | null;
  /** What it is grouped by, when those groups have the same colours everywhere. */
  group?: string | null;
  title?: string;
  layout: TCardLayout;
};

export type TDashboard = Omit<TDashboardRow, "card_count" | "drawing"> & { filters: TFilterTree; cards: TCard[] };

/** A count is a whole number. Every other value is a decimal as text, or null for "no value". */
export type TValue = number | string | null;

/** Hours and days, or the code of a currency. */
export type TUnit = null | "hours" | "days" | (string & {});

export type TResultGroup = {
  key: string;
  label: string;
  color: string | null;
  values: TValue[];
  combined: TValue;
  empty_count: number;
  /** The same step of a line in the period before. */
  previous?: TValue[];
};

/** What the server computed for a card, for the viewer alone. */
export type TPeriod = { from: string; to: string };
export type TComparison = {
  date_key: string;
  days: number;
  current: TPeriod;
  previous: TPeriod & { total: TCardResult["total"] };
  changes: { absolute: TValue; relative: TValue }[];
};

/** One project or task over time. */
export type TTimelineBar = {
  key: string;
  label: string;
  start: string;
  end: string;
  project_id: string;
  total: number;
  done: number;
  late: number;
  ref?: string;
  place?: string;
  state_group?: TStateGroups;
};

export type TWorkloadRow = {
  key: string | null;
  label: string;
  cells: { week: string; value: string; limit: string | null; over: boolean }[];
};

export type TCardResult = {
  comparison?: TComparison;
  /** The days that were counted, when a period was chosen or the widget has one of its own. */
  period?: TPeriod & { date_key: string };
  /** A number over its last periods, the current one at the end. */
  trend?: (TPeriod & { value: TValue })[];
  /** What was chosen above the dashboard and does not change this widget. */
  skipped?: ("period" | "project" | "person")[];
  today?: string;
  bars?: TTimelineBar[];
  weeks?: TPeriod[];
  people?: TWorkloadRow[];
  /** What a workload adds up. */
  unit?: "hours" | "tasks";
  /** Tasks without a date, and tasks without an estimate, that could not be placed. */
  undated?: number;
  unestimated?: number;
  report_note?: string;
  history?: { first_day: string; note: string };
  computed_at: string;
  kind: TCardKind;
  measures: { label: string; fn: TMeasure["fn"]; unit: TUnit }[];
  combined: null | { op: NonNullable<TCardSpec["combine"]>; unit: TUnit };
  groups: TResultGroup[];
  total: { values: TValue[]; combined: TValue; empty_count: number; count: number };
  truncated: boolean;
  rows?: TTaskRow[];
  /** Whether a list, a timeline or a workload has more rows than it shows. */
  more?: boolean;
  days?: Record<string, number>;
  from?: string;
  to?: string;
  share?: number | null;
  /** Whether items the viewer cannot open may be left out. Decided without the data. */
  scope_notice: boolean;
  /** The keys of conditions that were left out, because their field is not available. */
  ignored: string[];
  /** A problem of the card, such as a field that is gone. Then there are no numbers. */
  error: null | { code: string; message: string };
};

/** One card's place sent to `PATCH /dashboards/{id}/`. */
export type TLayoutPlace = TCardLayout & { card: string };

export type TDrillState = { name: string; color: string; group: TStateGroups };

export type TDrillPerson = { id: string; display_name: string; avatar_url?: string | null };

/** One item returned by `…/cards/{card}/items/`, shaped like Plane's list row. */
export type TDrillItem = {
  id: string;
  kind?:
    | "work_item"
    | "request"
    | "time_entry"
    | "meeting"
    | "cycle_day"
    | "status_interval"
    | "project_budget"
    | "form_answer"
    | "availability";
  booked_hours?: string;
  free_hours?: string;
  open_assignments?: number;
  budget_amount?: string;
  spent_amount?: string;
  unpriced_entries?: number;
  currency?: string;
  snapshot_day?: string;
  completed?: boolean;
  entered_at?: string;
  left_at?: string | null;
  history_label?: string | null;
  target?: { kind: string; state: string; due_at: string | null };
  approval_step?: { name: string; number: number; state: string; target_state: string; due_at: string | null };
  starts_at?: string;
  ends_at?: string;
  form_id?: string;
  answered_on?: string;
  issue_id?: string;
  logged_by?: TDrillPerson;
  entry_date?: string;
  minutes?: number;
  code?: string;
  name: string;
  project_id: string;
  project_identifier?: string | null;
  sequence_id?: number;
  state_id?: string | null;
  state?: TDrillState | null;
  priority?: TIssuePriorities | null;
  assignee_ids?: string[];
  assignees?: TDrillPerson[];
  target_date?: string | null;
  pz?: {
    number: string;
    assignment?: TApprovalRow["pz"]["assignment"];
    status?: { standard: TRequestStatus; label: string; phrase?: string };
  };
};

export type TCardItemsPage = {
  results: TDrillItem[];
  next_cursor: string | null;
  total_count?: number;
  count?: number;
};

export type TCardItemsQuery = {
  filters: TFilterTree;
  group?: string;
  empty?: boolean;
  cursor?: string;
  per_page?: number;
};
