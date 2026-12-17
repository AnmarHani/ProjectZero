// SPDX-License-Identifier: AGPL-3.0-only

import { API_BASE_URL } from "@plane/constants";
import type { TOdError } from "@/orgdesk/services/od-api.service";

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

/** What the AI server writes, while it writes it. Aborting the signal stops the server. Axios cannot read a stream. */
export async function* askAi(request: TAiRequest, signal: AbortSignal): AsyncGenerator<TAiEvent> {
  const response = await fetch(`${API_BASE_URL}/api/od/ai/write`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });
  if (!response.ok || !response.body) throw (await response.json()) as TOdError;

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let held = "";
  while (true) {
    // eslint-disable-next-line no-await-in-loop -- the pieces come one after the other
    const { done, value } = await reader.read();
    if (done) return;
    const events = (held + value).split("\n\n");
    held = events.pop() ?? "";
    for (const event of events) {
      // Lines that begin with a colon only keep the connection open.
      const found = /^event: (.+)\ndata: (.+)$/.exec(event);
      if (found) yield { name: found[1], data: JSON.parse(found[2]) } as TAiEvent;
    }
  }
}
