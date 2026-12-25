// SPDX-License-Identifier: AGPL-3.0-only

import { API_BASE_URL } from "@plane/constants";
import type { TPzError } from "@/projectzero/services/pz-api.service";

/**
 * The events of an answer, while the AI server writes it. Aborting the signal stops the server. Axios cannot read a
 * stream. A refusal is thrown as a `TPzError`.
 */
export async function* streamEvents<TEvent>(path: string, body: object, signal: AbortSignal): AsyncGenerator<TEvent> {
  const response = await fetch(`${API_BASE_URL}/api/pz${path}`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok || !response.body) throw (await response.json()) as TPzError;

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
      if (found) yield { name: found[1], data: JSON.parse(found[2]) } as TEvent;
    }
  }
}
