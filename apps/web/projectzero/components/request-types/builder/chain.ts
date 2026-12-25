// SPDX-License-Identifier: AGPL-3.0-only

import type { TEntry } from "@/projectzero/services/access.service";
import { WORKING_DAY, WORKING_HOUR } from "@/projectzero/components/requests/approvals/duration";
import type { TChainStep, TStepAlternative, TStepApprover } from "../types";
import { swap } from "./form-edit";
import type { TStep } from "./form-edit";

/** The server refuses more. */
export const MOST_STEPS = 10;
export const MOST_TARGET_MINUTES = 525_600;
export const TARGET_UNIT_MINUTES = { hours: WORKING_HOUR, days: WORKING_DAY };
export type TTargetUnit = keyof typeof TARGET_UNIT_MINUTES;

export const newStep = (): TChainStep => ({
  key: crypto.randomUUID(),
  name: { en: "", ar: "" },
  rule: "all",
  approvers: [],
  alternative: [],
  target: null,
  hand_over: false,
});

/** Previous drafts carry working minutes in escalate_after. They never opted in to hand-over. */
export function normalizedStep({ escalate_after, remind_after: _oldReminder, ...step }: TChainStep): TChainStep {
  const priorTarget = typeof escalate_after === "number" ? { minutes: escalate_after } : escalate_after;
  return {
    ...step,
    alternative: step.alternative ?? [],
    target: step.target === undefined ? (priorTarget ?? null) : step.target,
    hand_over: step.target === undefined && priorTarget ? false : (step.hand_over ?? false),
  };
}

export const toAlternatives = (entries: TEntry[]): TStepAlternative[] =>
  entries.flatMap(({ kind, id }) => (id && (kind === "person" || kind === "team") ? [{ kind, id }] : []));

export function targetMinutes(amount: string, unit: TTargetUnit): number | null {
  const minutes = Math.round(Number(amount) * TARGET_UNIT_MINUTES[unit]);
  return Number.isFinite(minutes) && minutes >= 1 && minutes <= MOST_TARGET_MINUTES ? minutes : null;
}

/** Clearing the target also clears consent to hand over. */
export const changedTarget = (minutes: number | null): Partial<TChainStep> =>
  minutes === null ? { target: null, hand_over: false } : { target: { minutes } };

/** One place up or down. Null when there is no further place. */
export const moveStep = (steps: TChainStep[], key: string, by: TStep) =>
  swap(
    steps,
    steps.findIndex((step) => step.key === key),
    by
  );

/** Whether "everyone" and "any one" can differ. A team has several members, and a department several managers. */
export const reachesSeveral = ({ approvers }: TChainStep) =>
  approvers.length > 1 ||
  approvers.some((one) => one.kind === "team" || (one.kind === "role" && one.role === "department_manager"));

/** The picker knows a role by its key, as it knows a person by the ID. */
export const toApprovers = (entries: TEntry[]): TStepApprover[] =>
  entries.map(({ kind, id }) => (kind === "role" ? { kind, role: id } : { kind, id }) as TStepApprover);

export const keyOfApprover = (approver: TStepApprover) => (approver.kind === "role" ? approver.role : approver.id);
