// SPDX-License-Identifier: AGPL-3.0-only

import { streamEvents } from "@/projectzero/ai/stream";
import { PzApiService } from "./pz-api.service";

export const AI_LIMITS = [
  "per_person_hourly",
  "organization_daily",
  "parallel",
  "context_tokens",
  "first_word_seconds",
] as const;
export type TAiLimit = (typeof AI_LIMITS)[number];

export const AI_PROVIDERS = ["openai_compatible", "openai", "anthropic", "gemini"] as const;
export type TAiProvider = (typeof AI_PROVIDERS)[number];

export const AI_CAPABILITIES = ["chat", "text", "actions", "dashboards"] as const;
export type TAiCapability = (typeof AI_CAPABILITIES)[number];

export const PROVIDER_DEFAULT_BASE_URLS: Record<TAiProvider, string> = {
  openai_compatible: "",
  openai: "https://api.openai.com/v1",
  anthropic: "https://api.anthropic.com",
  gemini: "https://generativelanguage.googleapis.com",
};

/** `explanation` is in the reader's language. It is null when everything works. */
export type TAiReport = {
  address: string;
  model: string;
  reachable: boolean;
  model_found: boolean | null;
  first_word_seconds: number | null;
  words_per_second: number | null;
  proposal_readable: boolean | null;
  schema_ok?: boolean | null;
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

/** What the server recommends as a limit. No value means that it cannot tell, and `reason` says why. 0 is unlimited. */
export type TAiAdvice = { value: number | null; reason: string } & Record<string, string | number | null>;

/** In the limits of requests, 0 is unlimited. */
export type TAiSettings = Record<TAiLimit, number> & {
  enabled: boolean;
  address: string;
  model: string;
  key_set: boolean;
  last_test: TAiReport | null;
  /** The requests of everybody in the last 24 hours. */
  organization_used: number;
  recommended: Partial<Record<TAiLimit, TAiAdvice>>;
  /** In bytes. Null cannot be read, and a container with 0 has no limit of its own. */
  memory: { machine: number | null; container: number | null };
};

export type TAiChanges = Partial<Record<TAiLimit, number>> & {
  enabled?: boolean;
  address?: string;
  key?: string;
  model?: string;
  /** After the warning that texts will leave the organization's network. */
  confirm_public?: boolean;
};

/** The server that turns speech into text. Without an address, browsers do it by themselves. */
export type TSpeechServer = { address: string; model: string; key_set: boolean };

/** A server as it is typed, saved or not. Without a key the saved one is used, if the address is the saved one. */
export type TAiServer = { address: string; key: string };

export type TAiTestEvent =
  | { name: "waiting"; data: { position: number } }
  | { name: "first_word"; data: { seconds: number } }
  | { name: "done"; data: TAiReport };

export type TAiConnection = {
  id: string;
  name: string;
  provider: TAiProvider;
  base_url: string;
  model: string;
  key_set: boolean;
  is_external: boolean;
  last_test_ok: boolean | null;
  last_test_at: string | null;
  last_test_error: string;
  last_test_message: string;
  last_test_report: TAiReport | null;
  assigned_capabilities: TAiCapability[];
  created_at: string;
  updated_at: string;
};

export type TAiConnectionInput = {
  name: string;
  provider: TAiProvider;
  base_url: string;
  api_key?: string;
  model: string;
  confirm_public?: boolean;
};

export type TAiConnectionUpdate = Partial<TAiConnectionInput> & {
  clear_key?: boolean;
};

export type TAiConnectionUsage = {
  capabilities: TAiCapability[];
  in_use: boolean;
};

export type TAiConnectionSummary = {
  id: string;
  name: string;
  provider: TAiProvider;
  base_url: string;
  model: string;
  is_external: boolean;
  last_test_ok: boolean | null;
  last_test_at: string | null;
  last_test_error: string;
};

export type TAiCapabilityItem = {
  capability: TAiCapability;
  connection_id: string | null;
  connection: TAiConnectionSummary | null;
  enabled: boolean;
  extra_instructions: string;
  allow_agentic: boolean;
  supports_agentic: boolean;
  default_prompt: string;
};

export type TAiCapabilityUpdate = {
  connection_id?: string | null;
  extra_instructions?: string;
  allow_agentic?: boolean;
};

export type TAiModelsRequest = {
  provider: TAiProvider;
  base_url: string;
  api_key?: string;
  connection_id?: string | null;
};

class AiSettingsService extends PzApiService {
  // Legacy single-server endpoints (kept for backwards compatibility).
  load = () => this.call<TAiSettings>("get", "/settings/ai/");
  save = (changes: TAiChanges) => this.call<TAiSettings>("put", "/settings/ai/", changes);
  models = (server: TAiServer) =>
    this.call<{ models: string[]; warning: "public_address" | null }>("post", "/settings/ai/models/", server);
  test = (server: TAiServer & { model: string; first_word_seconds: number }, signal: AbortSignal) =>
    streamEvents<TAiTestEvent>("/ai/test", server, signal);

  // Multi-provider AI connections (View 1).
  listConnections = () => this.call<{ connections: TAiConnection[] }>("get", "/ai/connections/");
  createConnection = (body: TAiConnectionInput) => this.call<TAiConnection>("post", "/ai/connections/", body);
  updateConnection = (id: string, body: TAiConnectionUpdate) =>
    this.call<TAiConnection>("patch", `/ai/connections/${id}/`, body);
  deleteConnection = (id: string, force = false) =>
    this.call<{ deleted: boolean; unassigned_capabilities: TAiCapability[] }>(
      "delete",
      `/ai/connections/${id}/${force ? "?force=1" : ""}`
    );
  connectionUsage = (id: string) => this.call<TAiConnectionUsage>("get", `/ai/connections/${id}/usage/`);
  fetchModels = (body: TAiModelsRequest) =>
    this.call<{ models: string[]; warning: "public_address" | null }>("post", "/ai/connections/models/", body);
  testConnection = (id: string, signal: AbortSignal) =>
    streamEvents<TAiTestEvent>(`/ai/connections/${id}/test/`, {}, signal);
  testDraft = (body: TAiModelsRequest & { model: string }, signal: AbortSignal) =>
    streamEvents<TAiTestEvent>("/ai/connections/test/", body, signal);

  speech = () => this.call<TSpeechServer>("get", "/settings/ai/speech/");
  /** Tries the server first, so this may take a while and only keeps one that works. */
  saveSpeech = (server: { address: string; model?: string; key?: string; confirm_public?: boolean }) =>
    this.call<TSpeechServer>("put", "/settings/ai/speech/", server);
  /** The words of a recording. */
  textOf = async (recording: Blob, language: "en" | "ar", signal: AbortSignal) => {
    const form = new FormData();
    form.append("audio", recording, "speech.wav");
    form.append("language", language);
    return (await this.call<{ text: string }>("post", "/ai/speech/", form, { signal })).text;
  };

  // Per-type AI capability routing (View 2).
  listTypes = () => this.call<{ types: TAiCapabilityItem[] }>("get", "/ai/types/");
  updateType = (capability: TAiCapability, body: TAiCapabilityUpdate) =>
    this.call<TAiCapabilityItem>("patch", `/ai/types/${capability}/`, body);
  assignAllTypes = (connection_id: string | null) =>
    this.call<{ types: TAiCapabilityItem[] }>("post", "/ai/types/assign-all/", { connection_id });
}

export const aiSettingsService = new AiSettingsService();
