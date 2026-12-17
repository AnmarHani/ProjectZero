// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "@/orgdesk/services/me.service";
import type { TPortalStep } from "@/orgdesk/services/portal.service";
import type { TDecision, TRouteStep, TRouteStop, TStopState } from "../types";

/** A line under the name of a stop: `od-approvals:stop.<key>`, and what goes into it. */
export type TStopLine =
  | { key: "people" | "any_of" | "all_of"; names: string[] }
  | { key: "sent" | TDecision["decision"]; at: string }
  | { key: "comment"; text: string }
  | { key: "waiting"; since: string }
  | { key: "progress"; approved: number; of: number }
  | { key: "skipped"; reason: string | null }
  | { key: "nobody" | "flagged" };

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

const decided = ({ by, decision, at, comment }: TDecision): TStopLine[] => [
  ...(by ? [{ key: "people" as const, names: [by.display_name] }] : []),
  { key: decision, at },
  ...(comment ? [{ key: "comment" as const, text: comment }] : []),
];

function linesOf({ state, rule, approvers, decisions, progress, flagged, since, skip_reason: reason }: TRouteStep) {
  const named = (wanted: "waiting" | "upcoming") =>
    approvers.filter((one) => one.state === wanted).map(({ display_name }) => display_name);
  const lines = decisions.flatMap(decided);
  if (state === "skipped") lines.push({ key: "skipped", reason });
  if (state === "not_started" && named("upcoming").length > 0) lines.push(asked(rule, named("upcoming")));
  if (state === "current") {
    const waiting = named("waiting");
    const isCounted = rule === "all" && progress.of > 1;
    if (waiting.length === 0) lines.push({ key: "nobody" });
    else lines.push(asked(rule, waiting, !isCounted && waiting.length > 1));
    if (since) lines.push({ key: "waiting", since });
    if (isCounted) lines.push({ key: "progress", ...progress });
  }
  if (flagged) lines.push({ key: "flagged" });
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
export const fromChain = (steps: TPortalStep[], department: string): TStop[] => {
  const state = "not_started";
  return [
    ...steps.map(({ number, name, rule, approvers }): TStop => {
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
