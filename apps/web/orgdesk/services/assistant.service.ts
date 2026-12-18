// SPDX-License-Identifier: AGPL-3.0-only

import type { TResult } from "@/orgdesk/assistant/ask";
import { OdApiService } from "./od-api.service";

export type TAssistantMeta = {
  /** As the last test on the settings page measured the AI server. */
  speed: "fast" | "usable" | "slow" | "unknown";
  /** How long a plan of five actions takes. */
  plan_seconds: number | null;
  max_steps: number;
  left_this_hour: number | null;
  places: { can_add: boolean };
};

/** A checked action as it was signed, with what the person corrected. */
export type TRunStep = { signed: string; fields: Record<string, unknown>; anyway: boolean };

/** What a run did. `id` is the plan's. */
export type TRun = { id: string; results: TResult[] };

class AssistantService extends OdApiService {
  meta = () => this.call<TAssistantMeta>("get", "/assistant/meta/");
  /** Runs each step once. A second call with the same steps answers with what the first did. */
  run = (steps: TRunStep[]) => this.call<TRun>("post", "/assistant/run/", { steps });
  /** The newest run of the last 24 hours, for a window whose connection broke while it ran. */
  latest = () => this.call<TRun | { id: null }>("get", "/assistant/runs/latest/");
}

export const assistantService = new AssistantService();
