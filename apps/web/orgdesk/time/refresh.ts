// SPDX-License-Identifier: AGPL-3.0-only

import { mutate } from "swr";

/**
 * Asks again for every piece of time on screen: an item's time, the person's timer and their week. One entry
 * shows in all three, so a change made in one place refreshes the others.
 */
export const refreshTime = () => mutate((key) => typeof key === "string" && key.startsWith("od-time:"));
