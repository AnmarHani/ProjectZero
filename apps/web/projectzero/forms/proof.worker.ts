// SPDX-License-Identifier: AGPL-3.0-only

import { solve } from "./proof";
import type { TChallenge } from "./proof";

// Beside the page, so that nothing on it waits.
// oxlint-disable-next-line unicorn/require-post-message-target-origin -- a worker has no origin
self.addEventListener("message", ({ data }: MessageEvent<TChallenge>) => self.postMessage(solve(data)));
