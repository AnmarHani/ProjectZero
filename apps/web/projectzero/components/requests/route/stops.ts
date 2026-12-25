// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "@/projectzero/services/me.service";
import type { TPortalStep } from "@/projectzero/services/portal.service";
import type { TDecision, TRouteStep, TRouteStop, TSkipReason, TStepAssignmentRole, TStopState } from "../types";

/** A line under the name of a stop: `pz-approvals:stop.<key>`, and what goes into it. */
export type TStopLine =
  | { key: "people" | "any_of" | "all_of"; names: string[] }
  | { key: "sent" | TDecision["decision"]; at: string }
  | { key: "comment"; text: string }
  | { key: "waiting"; since: string }
  | { key: "late"; minutes: number }
  | { key: "handed_over"; names: string[]; at: string }
  | { key: "alternate_decider" | "manager_decider"; name: string }
  | { key: "decided_for" | "can_decide_for"; name: string; other: string }
  | { key: "counts_for"; names: string[] }
  | { key: "progress"; approved: number; of: number }
  | { key: "skipped"; reason: TSkipReason | null }
  | { key: "nobody" | "flagged" | "flagged_alternative" };

/** A stop as it is drawn, before it has a language. */
export type TStop = {
  state: TStopState;
  title:
    | { kind: "submitted" | "done" }
    | { kind: "work"; department: string }
    | { kind: "step"; number: number; name: TName };
  lines: TStopLine[];
};

const asked = (rule: TRouteStep["rule"], names: string[], isSeveral = names.length > 1): TStopLine => ({
  key: isSeveral ? `${rule}_of` : "people",
  names,
});

const whoDecided = (name: string, role?: TStepAssignmentRole): TStopLine => {
  if (role === "alternative") return { key: "alternate_decider", name };
  if (role === "managers") return { key: "manager_decider", name };
  return { key: "people", names: [name] };
};

function linesOf(step: TRouteStep) {
  const { state, rule, approvers, decisions, progress, flagged, since, skip_reason: reason } = step;
  const named = (wanted: "waiting" | "upcoming") =>
    approvers.filter((one) => one.state === wanted).map(({ display_name }) => display_name);
  const lines: TStopLine[] = [];
  for (const { by, for: other, also_counts_for: others = [], decision, at, comment } of decisions) {
    if (by && other) lines.push({ key: "decided_for", name: by.display_name, other: other.display_name });
    else if (by) lines.push(whoDecided(by.display_name, approvers.find(({ id }) => id === by.id)?.as));
    lines.push({ key: decision, at });
    if (others.length > 0) lines.push({ key: "counts_for", names: others.map(({ display_name }) => display_name) });
    if (comment) lines.push({ key: "comment", text: comment });
  }
  if (state === "skipped") lines.push({ key: "skipped", reason });
  if (state === "not_started" && named("upcoming").length > 0) lines.push(asked(rule, named("upcoming")));
  if (state === "current") {
    const waiting = named("waiting");
    const isCounted = rule === "all" && progress.of > 1;
    if (waiting.length === 0) lines.push({ key: "nobody" });
    else lines.push(asked(rule, waiting, !isCounted && waiting.length > 1));
    for (const { state: asks, stand_in: standIn, display_name: other } of approvers)
      if (asks === "waiting" && standIn) lines.push({ key: "can_decide_for", name: standIn.display_name, other });
    if (since) lines.push({ key: "waiting", since });
    if (isCounted) lines.push({ key: "progress", ...progress });
  }
  if (step.late_minutes != null) lines.push({ key: "late", minutes: step.late_minutes });
  if (step.handed_over_at) {
    const names = approvers
      .filter((entry) => entry.as === "alternative" || entry.as === "managers")
      .map(({ display_name }) => display_name);
    lines.push({ key: "handed_over", names, at: step.handed_over_at });
  }
  if (flagged)
    lines.push({
      key: approvers.some((entry) => entry.as === "alternative") ? "flagged_alternative" : "flagged",
    });
  return lines;
}

/** The way of a request, with what happened at each stop and who is asked next. */
export const toStops = (route: TRouteStop[], department: string): TStop[] =>
  route.map((stop) => {
    const { state } = stop;
    switch (stop.kind) {
      case "submitted": {
        const by: TStopLine[] = stop.by ? [{ key: "people", names: [stop.by.display_name] }] : [];
        return { state, title: { kind: "submitted" }, lines: [...by, { key: "sent", at: stop.at }] };
      }
      case "step":
        return { state, title: { kind: "step", number: stop.number, name: stop.name }, lines: linesOf(stop) };
      case "work":
        return { state, title: { kind: "work", department }, lines: [] };
      default:
        return { state, title: { kind: "done" }, lines: [] };
    }
  });

/** What comes after sending, with the people as the manager of the department wrote them. */
export const fromChain = (steps: (TPortalStep & { isSkipped?: boolean })[], department: string): TStop[] => {
  const state = "not_started";
  return [
    ...steps.map(({ number, name, rule, approvers, isSkipped }): TStop => {
      if (isSkipped)
        return { state: "skipped", title: { kind: "step", number, name }, lines: [{ key: "skipped", reason: null }] };
      const names = approvers.map(({ label }) => label);
      const isSeveral = names.length > 1 || approvers.some(({ count }) => count !== null);
      return {
        state,
        title: { kind: "step", number, name },
        lines: names.length > 0 ? [asked(rule, names, isSeveral)] : [],
      };
    }),
    { state, title: { kind: "work", department }, lines: [] },
    { state, title: { kind: "done" }, lines: [] },
  ];
};
