// SPDX-License-Identifier: AGPL-3.0-only

import type { TCardKind, TCardSpec, TFilterTree } from "../types";
import { mergeFilterTrees } from "../visit-filters";
import { BUILTIN_DATES, BUILTIN_GROUPS, changeKind, emptySpec, sourcesFor, subjectOf } from "./spec";
import type { TSource } from "./spec";

/** What a person can want to see. Each question leads to the widgets that answer it. */
export type TQuestion = keyof typeof QUESTIONS;
export type TLook = { kind: TCardKind; display?: TCardSpec["display"] };

const QUESTIONS = {
  how_many: [{ kind: "number" }],
  splits: [
    { kind: "pie" },
    { kind: "bar", display: "ranked" },
    { kind: "bar" },
    { kind: "pie", display: "pie" },
    { kind: "pie", display: "battery" },
    { kind: "table" },
  ],
  changes: [{ kind: "line" }, { kind: "bar" }, { kind: "table" }],
  most: [{ kind: "bar", display: "ranked" }, { kind: "bar" }, { kind: "table" }],
  late: [{ kind: "task_list" }, { kind: "calendar" }],
  list: [{ kind: "task_list" }, { kind: "calendar" }],
  timeline: [{ kind: "timeline" }],
  workload: [{ kind: "workload" }],
  goal: [{ kind: "goal" }, { kind: "progress" }],
  text: [{ kind: "text" }],
} satisfies Record<string, TLook[]>;

export const QUESTION_KEYS = Object.keys(QUESTIONS) as TQuestion[];
export const looksFor = (question: TQuestion): TLook[] => QUESTIONS[question];
/** What to draw for a question. Late tasks are marked in the list. */
export const drawingOf = (question: TQuestion) => ({
  ...looksFor(question)[0],
  group: question === "late" ? question : undefined,
});

const LATE: Partial<Record<TSource, TFilterTree>> = {
  work_items: {
    and: [{ state_group__in: "backlog,unstarted,started,blocked" }, { target_date__relative: "before_today" }],
  },
  approval_steps: { approval_target_state__in: "late" },
};
const PEOPLE = new Set(["assignees__id", "user_id", "approver"]);
const peopleOf = (source: TSource) => BUILTIN_GROUPS[source].find((key) => PEOPLE.has(key));

const isLate = (spec: TCardSpec) =>
  subjectOf(spec) === "late_tasks" || JSON.stringify(spec.filters ?? {}).includes('"approval_target_state__in":"late"');

export const sourcesOf = (question: TQuestion, kind: TCardKind): readonly TSource[] =>
  question === "late"
    ? (Object.keys(LATE) as TSource[])
    : question === "changes"
      ? sourcesFor("line").filter((source) => BUILTIN_DATES[source].length)
      : sourcesFor(kind);

/** How much of a source is done, out of all of it. */
const DONE: Partial<Record<TSource, string>> = {
  work_items: "completed_items",
  service_targets: "met_targets",
  request_ratings: "rated_requests",
};

/** The same answer in another look. */
export function withLook({ kind, display }: TLook, spec: TCardSpec): TCardSpec {
  const next = changeKind({ ...spec, display }, kind);
  const done = DONE[next.source ?? "work_items"];
  if (kind !== "progress" || next.measures?.length !== 1 || !done) return next;
  return { ...next, measures: [{ fn: "sum", key: done }, { fn: "count" }], combine: "divide", target: null };
}

/** The question that a widget answers. */
export function questionOf(kind: TCardKind, spec: TCardSpec): TQuestion {
  if (kind === "number") return "how_many";
  if (kind === "progress" || kind === "goal") return "goal";
  if (kind === "timeline" || kind === "workload" || kind === "text") return kind;
  if (kind === "task_list" || kind === "calendar") return isLate(spec) ? "late" : "list";
  if (kind === "line" || spec.group_by?.bucket) return "changes";
  const people = peopleOf(spec.source ?? "work_items");
  return spec.display === "ranked" && (!people || PEOPLE.has(spec.group_by?.key ?? "")) ? "most" : "splits";
}

/** The widget that answers `question`, with as much of `spec` as it can use. */
export function answer(question: TQuestion, spec: TCardSpec): { kind: TCardKind; spec: TCardSpec } {
  const { kind, display }: TLook = QUESTIONS[question][0];
  const known = sourcesOf(question, kind);
  const source = spec.source && known.includes(spec.source) ? spec.source : known[0];
  if (question === "text") return { kind, spec: { text: spec.text ?? "" } };
  const next = spec.source === source ? changeKind({ ...spec, display }, kind) : emptySpec(kind, source);
  const own = emptySpec(question === "changes" ? "line" : "bar", source).group_by ?? null;
  switch (question) {
    case "splits":
      return { kind, spec: { ...next, group_by: next.group_by?.bucket ? own : next.group_by } };
    case "changes":
      return { kind, spec: { ...next, group_by: next.group_by?.bucket ? next.group_by : own } };
    case "most": {
      const key = peopleOf(source);
      return { kind, spec: { ...next, display, sort: "value_desc", group_by: key ? { key, bucket: null } : own } };
    }
    case "late":
      return { kind, spec: isLate(next) ? next : { ...next, filters: mergeFilterTrees(LATE[source], next.filters) } };
    default:
      return { kind, spec: next };
  }
}
