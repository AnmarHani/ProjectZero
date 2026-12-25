// SPDX-License-Identifier: AGPL-3.0-only

import { mutate } from "swr";

const LISTS = new Set(["pz-effort", "pz-workload"]);

/**
 * Asks again for every piece of time on screen: an item's time, the person's timer and their week, what is logged
 * beside an estimate, and the workload. One entry shows in all of them, so a change made in one place refreshes the
 * others.
 */
export const refreshTime = () =>
  mutate((key) => (typeof key === "string" ? key.startsWith("pz-time:") : Array.isArray(key) && LISTS.has(key[0])));
