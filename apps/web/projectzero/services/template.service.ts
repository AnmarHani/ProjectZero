// SPDX-License-Identifier: AGPL-3.0-only

import type { TProject } from "@plane/types";
import type { TItemValues } from "@/projectzero/fields/types";
import { toBody } from "./access.service";
import type { TEntry } from "./access.service";
import type { TName } from "./me.service";
import type { TRepeat } from "./personal-task.service";
import { PzApiService } from "./pz-api.service";

export type TTemplateKind = "work_item" | "cycle" | "project";
/** Which templates a list holds. Empty: all that one may use, made for a schedule or not. */
export type TTemplateOrigin = "" | "mine" | "shared" | "examples";

/** A template as the server lists it ("Endpoints"). */
export type TTemplate = {
  id: string;
  kind: TTemplateKind;
  name: TName;
  description: TName;
  owner: { id: string; display_name: string } | null;
  mine: boolean;
  example: boolean;
  hidden: boolean;
  sharing: {
    state: "private" | "shared";
    /** For whoever may share it: how far it reaches. Nobody else learns this. */
    reach: TTemplateReach | null;
    /** For whoever may share it; empty for anybody else. */
    audience: TEntry[];
    places: TTemplatePlace[];
  };
  version: { number: number; published_at: string } | null;
  has_draft: boolean;
  counts: Partial<Record<"variables" | "items" | "links" | "cycles" | "modules", number>>;
  uses: number;
  last_used_at: string | null;
  schedules: number;
  can: { use: boolean; change: boolean; share: boolean; delete: boolean; hide: boolean };
};

export type TTemplateReach = { everyone: boolean; people: number; places: number };

export type TLibraryOrder = "recent" | "name" | "uses";
export type TOrphan = Pick<TTemplate, "id" | "kind" | "name" | "owner" | "uses" | "last_used_at"> & {
  audience: number;
  places: number;
};
export type TTemplateList = { results: TTemplate[]; next_cursor: string | null };

/** What saving a work item, a cycle or a project leaves out, with counts and a sentence to show. */
export type TLeftOut = { what: string; count: number; label: string };
export type TSavePreview = { counts: TTemplate["counts"]; left_out: TLeftOut[]; never_saved: string };
export type TSaved = TTemplate & { left_out: TLeftOut[]; never_saved: string };
export type TSaveFrom = {
  source: { kind: TTemplateKind; id: string };
  name?: { en: string; ar: string };
  people_as_variables?: boolean;
};

/** A value the person fills in when the template is used ("Variables"). */
export type TVariableType = "text" | "long_text" | "number" | "money" | "date" | "person" | "choice" | "yes_no";
type TTwoNames = { en?: string; ar?: string };
export type TVariable = {
  key: string;
  type: TVariableType;
  name: TTwoNames;
  help?: TTwoNames;
  required?: boolean;
  /** A date's is a rule, a person's `{role: "creator"}`. */
  default?: unknown;
  options?: { key: string; name: TTwoNames }[];
  options_from?: "priority" | { field: string };
  currency?: string;
};
export type TCycleDraft = {
  n: number;
  name: string;
  description?: string | null;
  start?: string | null;
  end?: string | null;
};
export type TFeature = "cycles" | "modules" | "views" | "pages" | "intake" | "time_tracking";
export type TModuleStatus = "backlog" | "planned" | "in-progress" | "paused" | "completed" | "cancelled";
export type TTemplateLead = { var: string } | { role: "creator" } | { user: string };
export type TModuleDraft = {
  n: number;
  name: string;
  description?: string | null;
  start?: string | null;
  due?: string | null;
  status?: TModuleStatus;
  lead?: TTemplateLead | null;
};
export type TTemplateLabel = { name: string; name_ar?: string; color?: string };
export type TTemplateState = TTemplateLabel & {
  group: "backlog" | "unstarted" | "started" | "blocked" | "completed" | "cancelled";
  default?: boolean;
};
export type TTemplateView = {
  name: string;
  description?: string;
  filters?: Record<string, unknown>;
  display_filters?: Record<string, unknown>;
  display_properties?: Record<string, unknown>;
  rich_filters?: Record<string, unknown>;
};
export type TProjectDraft = {
  name?: string;
  description?: string;
  kind?: "project" | "list";
  lead?: TTemplateLead | null;
  features?: Partial<Record<TFeature, boolean>>;
  status_set?: { name: string } | null;
  states?: TTemplateState[];
  labels?: TTemplateLabel[];
  views?: TTemplateView[];
  estimate?: { name: string; type: "categories" | "points"; points: string[] } | null;
  fields?: unknown[];
  types?: unknown[];
};
export type TPayload = {
  format: number;
  kind: TTemplateKind;
  variables: TVariable[];
  next_item?: number;
  items?: unknown[];
  cycles?: TCycleDraft[];
  modules?: TModuleDraft[];
  links?: unknown[];
  project?: TProjectDraft | null;
};
/** With what its published version holds; a draft only for whoever may change it. */
export type TTemplateDetail = TTemplate & {
  payload: TPayload | null;
  draft?: TPayload | null;
  draft_rev?: number;
  /** For whoever may share it: the project it was saved from (unnamed to who cannot open it), and the people it sets
   * by name. */
  source_project?: { id: string; name: string } | { id: null; name: null } | null;
  named_people?: { id: string; display_name: string }[];
};

/** Where a template is offered: in every project and list inside it. */
export type TTemplatePlaceKind = "organization" | "department" | "folder" | "project";
export type TTemplatePlace = { kind: TTemplatePlaceKind; id: string | null; label: string };

/** Where it is used: a project for a work item or a cycle, a place for a new project or list. */
export type TTarget = { project: string } | { department?: string; folder?: string; kind?: "project" | "list" };
export type TRow = {
  start?: string | null;
  values: Record<string, unknown>;
  project?: {
    name?: string;
    identifier?: string;
    lead?: string | null;
    description?: string;
    cover_image?: string;
    cover_image_asset?: string | null;
    logo_props?: TProject["logo_props"];
  };
};
export type TUse = { version?: number | "draft"; target: TTarget; rows: TRow[]; create_labels?: boolean };

/** `at` is `var:<key>`, `start`, `item:<n>.<part>`, `cycle:<n>.<part>` or `project.<part>`. */
export type TPlanProblem = { at: string; code: string; message: string };
export type TPlanLeftOut = { at: string; what: string; why: string };
type TPerson = { id: string; display_name: string };
export type TPlanLink = { from: number; to: number; type: "FS" | "SS" | "FF" | "SF" | "relates_to"; lag_days: number };
export type TPlannedItem = {
  type?: { id: string | null; name: string } | null;
  fields?: TItemValues;
  modules: number[];
  n: number;
  parent: number | null;
  title: string;
  start: string | null;
  due: string | null;
  priority: string;
  state: { id: string | null; name: string; group: string } | null;
  assignees: TPerson[];
  labels: { id: string | null; name: string; create: boolean }[];
};
export type TPlannedCycle = { n: number; name: string; start: string | null; end: string | null };
export type TPlan = {
  ok: boolean;
  problems: TPlanProblem[];
  left_out: TPlanLeftOut[];
  adds_members: TPerson[];
  top: { kind: TTemplateKind; title: string; start: string | null; due: string | null } | null;
  items: TPlannedItem[];
  links: TPlanLink[];
  cycles: TPlannedCycle[];
  modules: { n: number; name: string }[];
  project: {
    name: string;
    identifier: string;
    lead?: string | null;
    kind?: "project" | "list";
    description?: string | null;
    status_set?: { name: string; id: string } | null;
    labels?: TTemplateLabel[];
    states?: TTemplateState[];
    views?: TTemplateView[];
  } | null;
  counts: { items: number; cycles: number; modules: number; links: number };
};
export type TPreview = {
  rows: Omit<TPlan, "adds_members" | "items" | "cycles" | "modules" | "project" | "links">[];
  plan: TPlan;
};

export type TRunState = "queued" | "running" | "done" | "partly" | "failed" | "undone";
export type TRun = {
  id: string;
  template: { id: string | null; label: string };
  kind: TTemplateKind;
  state: TRunState;
  total: number;
  done: number;
  failed: number;
  version: number | null;
  project: { id: string; name: string } | null;
  item_count: number;
  can_undo: boolean;
  undo_until: string | null;
  instances?: {
    position: number;
    state: "queued" | "running" | "done" | "failed" | "undone" | "kept";
    label: string;
    start: string | null;
    values: TRow["values"];
    project: TRow["project"];
    kept: { ref: string | null; by: { id: string; display_name: string } | null } | null;
    root: { kind: TTemplateKind; id: string; ref: string; name: string; project_id: string } | null;
    error: { code: string; message: string; at: string | null } | null;
  }[];
};
export const isWorking = (run: TRun) => run.state === "queued" || run.state === "running";

/** What the editor may change. A draft is saved only over the revision it was read at, else `409 stale_draft`. */
export type TTemplateChange = {
  name?: { en: string; ar: string };
  description?: { en: string; ar: string };
  draft?: TPayload | null;
  draft_rev?: number;
};
export type TVersion = {
  number: number;
  published_at: string;
  published_by: { id: string; display_name: string } | null;
  counts: TTemplate["counts"];
  current: boolean;
};
/** What a date rule says in words, and what it gives for the sample, or why it cannot be read. */
export type TRuleCheck = {
  ok: boolean;
  sentence: string | null;
  canonical: string | null;
  result: string | null;
  errors: { code: string; message: string; from?: number; to?: number }[];
};
export type TRuleAsk = {
  rule: string;
  variables: { key: string; type: TVariableType; currency?: string; name?: { en: string; ar: string } }[];
  items: number[];
  cycles: { n: number; name?: string }[];
  sample: { start?: string; values?: Record<string, unknown> };
  wants?: "date" | "any";
};

/** What one work item, cycle or project was made from. The template is empty for whoever may not see it. */
export type TMadeFrom = {
  template: { id: string; label: string } | null;
  version: number | null;
  by: { id: string; display_name: string } | null;
  at: string;
};

/** A template made again and again in one project ("Recurring work"). */
export type TScheduleState = "on" | "paused" | "ended";
export type TScheduleValue = { value: unknown } | { rule: string };
export type TSchedule = {
  id: string;
  created_at: string;
  /** The label is empty for whoever may not see the template. */
  template: { id: string | null; label: string | null; kind: TTemplateKind | null };
  project: { id: string; name: string };
  owner: { id: string; display_name: string };
  mine: boolean;
  /** With `day` for months and years, the day of the month it keeps. */
  repeat: (TRepeat & { day?: number }) | null;
  after_done_days: number | null;
  ahead_days: number;
  /** Empty for whoever only sees it on a work item. */
  values: Record<string, TScheduleValue>;
  /** The work item "Repeat" was chosen on. */
  work_item: string | null;
  next_start_on: string | null;
  next_run_at: string | null;
  last_start_on: string | null;
  last_root_id: string | null;
  last_run: { id: string | null; state: TRunState; at: string } | null;
  state: TScheduleState;
  pause_reason: string | null;
  pause_message: string | null;
  ends_on: string | null;
  failures: number;
  can: { change: boolean; pause: boolean; resume: boolean; resume_as_me: boolean; delete: boolean; run_now: boolean };
};
/** `work_item` in place of `template` makes its template with the schedule. */
export type TScheduleAsk = {
  template?: string;
  work_item?: string;
  project: string;
  repeat?: TRepeat | null;
  after_done_days?: number | null;
  ahead_days?: number;
  values?: Record<string, TScheduleValue>;
  start_on?: string | null;
  ends_on?: string | null;
  state?: "on" | "paused";
  resume_as_me?: boolean;
};

class TemplateService extends PzApiService {
  /** With `project`, those shared with it or its department come first, and those that cannot be used there are left out. */
  list = (params: {
    origin?: TTemplateOrigin;
    order?: TLibraryOrder;
    kind?: TTemplateKind | "";
    q?: string;
    cursor?: string | null;
    project?: string | null;
  }) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) if (value) query.set(key, value);
    return this.call<TTemplateList>("get", `/templates/?${query.toString()}`);
  };
  orphans = () => this.call<{ results: TOrphan[] }>("get", "/templates/orphans/");
  setOwner = (id: string, owner: string) =>
    this.call<{ id: string; owner: NonNullable<TTemplate["owner"]> }>("put", `/templates/${id}/owner/`, { owner });
  duplicate = (id: string) => this.call<TTemplate>("post", `/templates/${id}/duplicate/`);
  /** Replaces who may use it and where it is offered. */
  share = (id: string, audience: TEntry[], places: TTemplatePlace[]) =>
    this.call<TTemplateDetail>("put", `/templates/${id}/sharing/`, {
      audience: toBody(audience),
      places: places.map(({ kind, id: placeId }) => (kind === "organization" ? { kind } : { kind, id: placeId })),
    });
  /** `409 used_by_schedule` names how many schedules use it; with `pauseSchedules` they are paused and told. */
  remove = (id: string, pauseSchedules = false) =>
    this.call<void>("delete", `/templates/${id}/${pauseSchedules ? "?pause_schedules=1" : ""}`);
  setHidden = (id: string, hidden: boolean) => this.call<TTemplate>("put", `/templates/${id}/hidden/`, { hidden });
  previewFrom = (body: TSaveFrom) => this.call<TSavePreview>("post", "/templates/from/?preview=1", body);
  saveFrom = (body: TSaveFrom) => this.call<TSaved>("post", "/templates/from/", body);
  previewSave = this.previewFrom;
  save = this.saveFrom;
  read = (id: string, version?: number) =>
    this.call<TTemplateDetail>("get", `/templates/${id}/${version ? "?version=" + version : ""}`);
  /** The plan of every row, and the whole plan of the first: nothing is made. */
  preview = (id: string, body: TUse) =>
    this.call<TPreview>("post", `/templates/${id}/preview/`, { ...body, cells: "values", detail: 0 });
  /** The same key makes the same run once, however often it is sent. */
  run = (id: string, body: TUse, key: string) =>
    this.call<TRun>(
      "post",
      `/templates/${id}/runs/`,
      { ...body, cells: "values" },
      { headers: { "Idempotency-Key": key } }
    );
  previewMany = (id: string, body: TUse, detail?: number) =>
    this.call<{ rows: TPreview["rows"]; plan: TPlan | null }>("post", `/templates/${id}/preview/`, {
      ...body,
      cells: "text",
      detail,
    });
  runMany = (id: string, body: TUse, key: string) =>
    this.call<TRun>(
      "post",
      `/templates/${id}/runs/`,
      { ...body, cells: "text" },
      { headers: { "Idempotency-Key": key } }
    );
  retryRows = (id: string, rows: (TRow & { position: number })[]) =>
    this.call<TRun>("post", `/template-runs/${id}/retry/`, { cells: "text", rows });
  undoRun = (id: string) => this.call<TRun>("post", `/template-runs/${id}/undo/`);
  runOf = (id: string) => this.call<TRun>("get", `/template-runs/${id}/`);
  create = (body: { kind: TTemplateKind; name: { en: string; ar: string } }) =>
    this.call<TTemplateDetail>("post", "/templates/", body);
  change = (id: string, body: TTemplateChange) => this.call<TTemplateDetail>("patch", `/templates/${id}/`, body);
  /** `400 template_has_problems` lists each problem with where it is; `409 nothing_to_publish` without a draft. */
  publish = (id: string) =>
    this.call<{ version: { number: number; published_at: string } }>("post", `/templates/${id}/publish/`);
  versions = (id: string) => this.call<{ results: TVersion[] }>("get", `/templates/${id}/versions/`);
  readVersion = (id: string, number: number) =>
    this.call<TTemplateDetail>("get", `/templates/${id}/?version=${number}`);
  /** The version becomes the draft, over the draft of `draftRev` if one is given. */
  restore = (id: string, number: number, draftRev?: number) =>
    this.call<TTemplateDetail>(
      "post",
      `/templates/${id}/versions/${number}/restore/`,
      draftRev === undefined ? {} : { draft_rev: draftRev }
    );
  checkRule = (body: TRuleAsk) => this.call<TRuleCheck>("post", "/templates/rules/check/", body);
  /** Those of one project, of one work item (the one it repeats and those it made), or else the caller's. */
  schedules = (params: { project?: string; work_item?: string; cursor?: string | null }) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) if (value) query.set(key, value);
    return this.call<{ results: TSchedule[]; next_cursor: string | null }>(
      "get",
      `/template-schedules/?${query.toString()}`
    );
  };
  /** `422 invalid_schedule` names the field; `422 schedule_has_problems` lists what its first one could not make. */
  previewSchedule = (body: TScheduleAsk) => this.call<TPreview>("post", "/template-schedules/preview/", body);
  addSchedule = (body: TScheduleAsk) => this.call<TSchedule>("post", "/template-schedules/", body);
  changeSchedule = (id: string, body: Partial<TScheduleAsk>) =>
    this.call<TSchedule>("patch", `/template-schedules/${id}/`, body);
  removeSchedule = (id: string) => this.call<void>("delete", `/template-schedules/${id}/`);
  runNow = (id: string) => this.call<TSchedule>("post", `/template-schedules/${id}/run-now/`);
  /** At most 200 IDs in all; what was not made from a template, or cannot be opened, is not in the answer. */
  madeFrom = (body: { work_items?: string[]; cycles?: string[]; projects?: string[] }) =>
    this.call<{ made: Record<string, TMadeFrom> }>("post", "/made-from/read/", body);
  /** What a date rule gives for a start date, as `YYYY-MM-DD`, or null. */
  dateOf = (rule: string, start: string | null) =>
    this.call<{ result: string | null }>("post", "/templates/rules/check/", {
      rule,
      sample: start ? { start } : {},
    }).then(({ result }) => result);
}

export const templateService = new TemplateService();
