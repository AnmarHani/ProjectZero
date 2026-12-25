// SPDX-License-Identifier: AGPL-3.0-only

import { UPDATE_STEPS } from "@/projectzero/services/server.service";
import type { TUpdate, TUpdateAnswer } from "@/projectzero/services/server.service";

export const isOver = ({ state }: TUpdate) => state !== "waiting" && state !== "running";

/** What to show after an answer of the server. For a moment it may know nothing about the update, or an older one. */
export function followed(shown: TUpdate, { update, version }: TUpdateAnswer): TUpdate {
  if (update?.id === shown.id) return update;
  return version === shown.version ? { ...shown, state: "done" } : shown;
}

export type TStepLine = { step: (typeof UPDATE_STEPS)[number]; state: "done" | "now" | "later" };

/** Each step with how far it is. */
export function stepLines({ state, step }: TUpdate): TStepLine[] {
  const at = state === "done" ? UPDATE_STEPS.length : UPDATE_STEPS.findIndex((each) => each === step);
  return UPDATE_STEPS.map((each, index) => ({
    step: each,
    state: index < at ? "done" : index === at ? "now" : "later",
  }));
}
