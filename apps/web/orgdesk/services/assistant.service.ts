// SPDX-License-Identifier: AGPL-3.0-only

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

class AssistantService extends OdApiService {
  meta = () => this.call<TAssistantMeta>("get", "/assistant/meta/");
}

export const assistantService = new AssistantService();
