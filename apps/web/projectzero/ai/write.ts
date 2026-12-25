// SPDX-License-Identifier: AGPL-3.0-only

import { streamEvents } from "./stream";

export type TAiRequest = {
  action: "improve" | "fix" | "shorter" | "longer" | "translate" | "custom";
  text: string;
  instruction?: string;
  target_language?: "en" | "ar";
};

/** `position` 1 is next in line. */
export type TAiEvent =
  | { name: "waiting"; data: { position: number } }
  | { name: "delta"; data: { text: string } }
  | { name: "done"; data: Record<string, never> }
  | { name: "error"; data: { code: string; message: string } };

/** What the AI server writes, while it writes it. */
export const askAi = (request: TAiRequest, signal: AbortSignal) => streamEvents<TAiEvent>("/ai/write", request, signal);
