// SPDX-License-Identifier: AGPL-3.0-only

import type { TEntry } from "@/orgdesk/services/access.service";
import type { TChainStep, TStepApprover } from "../types";
import { swap } from "./form-edit";
import type { TStep } from "./form-edit";

/** The server refuses more. */
export const MOST_STEPS = 10;

export const newStep = (): TChainStep => ({
  key: crypto.randomUUID(),
  name: { en: "", ar: "" },
  rule: "all",
  approvers: [],
});

/** One place up or down. Null when there is no further place. */
export const moveStep = (steps: TChainStep[], key: string, by: TStep) =>
  swap(
    steps,
    steps.findIndex((step) => step.key === key),
    by
  );

/** Whether "everyone" and "any one" can differ. A group has several members, and a department several managers. */
export const reachesSeveral = ({ approvers }: TChainStep) =>
  approvers.length > 1 ||
  approvers.some((one) => one.kind === "group" || (one.kind === "role" && one.role === "department_manager"));

/** The picker knows a role by its key, as it knows a person by the ID. */
export const toApprovers = (entries: TEntry[]): TStepApprover[] =>
  entries.map(({ kind, id }) => (kind === "role" ? { kind, role: id } : { kind, id }) as TStepApprover);

export const keyOfApprover = (approver: TStepApprover) => (approver.kind === "role" ? approver.role : approver.id);
