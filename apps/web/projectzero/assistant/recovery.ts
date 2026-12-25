// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { sortBy } from "lodash-es";
import type { TRun } from "@/projectzero/services/assistant.service";
import type { TResult } from "./ask";

/** This marker stays in tab memory. Later completions under the same plan ID make a new offer. */
export function runMarker({ id, results }: TRun) {
  const confirmed = results.filter((row) => row.state === "done").map((row) => row.n);
  return id + "/" + sortBy(confirmed).join(",");
}

/** The latest endpoint records successes only. Never label a missing reply as a failure or an unchecked step. */
export function afterInterruption(submitted: number[], confirmed: TResult[], message: string): TResult[] {
  return submitted.map(
    (n) =>
      confirmed.find((row) => row.n === n && row.state === "done") ?? {
        n,
        state: "unconfirmed",
        code: "unconfirmed",
        message,
        fields: [],
        thing: null,
        now: {},
      }
  );
}

/** A run can already exist before its first transaction commits. Poll reads only, never repeat a POST. */
export async function recoverConfirmation(
  planId: string,
  submitted: number[],
  latest: (signal: AbortSignal) => Promise<TRun | { id: null }>,
  signal: AbortSignal,
  delays = [0, 400, 900, 1800, 3500]
) {
  let confirmed: TResult[] | undefined;
  for (const delay of delays) {
    if (signal.aborted) return;
    // oxlint-disable-next-line no-await-in-loop -- recheck a pending run after the previous response
    if (delay) await new Promise<void>((resolve) => setTimeout(resolve, delay));
    if (signal.aborted) return;
    try {
      // oxlint-disable-next-line no-await-in-loop -- a complete response stops further requests
      const run = await latest(signal);
      if (signal.aborted) return;
      if (run.id !== planId) continue;
      confirmed = run.results.filter((row) => row.state === "done" && submitted.includes(row.n));
      if (submitted.every((n) => confirmed?.some((row) => row.n === n))) return confirmed;
    } catch {
      // The network may still be down. Keep successes that have already been confirmed.
    }
  }
  return confirmed;
}
