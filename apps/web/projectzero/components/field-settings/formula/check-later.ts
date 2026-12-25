// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TCheck } from "./formula.service";

/** Cancel scheduled checks and ignore late replies, even if a response arrived while the request was being aborted. */
export function checkLater(
  check: (signal: AbortSignal) => Promise<TCheck>,
  receive: (answer: TCheck) => void,
  failed: (error: TPzError) => void,
  waiting: () => void
) {
  const controller = new AbortController();
  const { signal } = controller;
  const slow = setTimeout(waiting, 1000);
  const timer = setTimeout(async () => {
    try {
      const answer = await check(signal);
      if (!signal.aborted) receive(answer);
    } catch (error) {
      if (!signal.aborted) failed(error as TPzError);
    } finally {
      clearTimeout(slow);
    }
  }, 400);
  return () => {
    clearTimeout(timer);
    clearTimeout(slow);
    controller.abort();
  };
}
