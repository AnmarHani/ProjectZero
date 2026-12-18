// SPDX-License-Identifier: AGPL-3.0-only

import { streamEvents } from "@/orgdesk/ai/stream";
import { OdApiService } from "./od-api.service";

export const AI_LIMITS = ["first_word_seconds", "per_person_hourly", "context_tokens", "parallel"] as const;
export type TAiLimit = (typeof AI_LIMITS)[number];

/** `explanation` is in the reader's language. It is null when everything works. */
export type TAiReport = {
  address: string;
  model: string;
  reachable: boolean;
  model_found: boolean | null;
  first_word_seconds: number | null;
  words_per_second: number | null;
  proposal_readable: boolean | null;
  /** How fast a plan is written; "unknown" when the server did not answer. */
  band: "fast" | "usable" | "slow" | "unknown";
  plan_seconds: number | null;
  /** From the server's own description, when it gives one. */
  context_tokens: number | null;
  slots: number | null;
  /** About how many short lines the model reads at once. */
  lines: number | null;
  explanation: string | null;
  at: string;
};

export type TAiSettings = Record<TAiLimit, number> & {
  enabled: boolean;
  address: string;
  model: string;
  key_set: boolean;
  last_test: TAiReport | null;
};

export type TAiChanges = Partial<Record<TAiLimit, number>> & {
  enabled?: boolean;
  address?: string;
  key?: string;
  model?: string;
  /** After the warning that texts will leave the organization's network. */
  confirm_public?: boolean;
};

/** A server as it is typed, saved or not. Without a key the saved one is used, if the address is the saved one. */
export type TAiServer = { address: string; key: string };

export type TAiTestEvent =
  | { name: "waiting"; data: { position: number } }
  | { name: "first_word"; data: { seconds: number } }
  | { name: "done"; data: TAiReport };

class AiSettingsService extends OdApiService {
  load = () => this.call<TAiSettings>("get", "/settings/ai/");
  save = (changes: TAiChanges) => this.call<TAiSettings>("put", "/settings/ai/", changes);
  models = (server: TAiServer) =>
    this.call<{ models: string[]; warning: "public_address" | null }>("post", "/settings/ai/models/", server);
  test = (server: TAiServer & { model: string; first_word_seconds: number }, signal: AbortSignal) =>
    streamEvents<TAiTestEvent>("/ai/test", server, signal);
}

export const aiSettingsService = new AiSettingsService();
