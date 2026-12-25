// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { Dates, Edge, Network, Task } from "./model";

export type Move = Dates & { id: string; previous: Dates };
export type Impact = { changes: Task[]; cascade: string | null };
class TimelineService extends PzApiService {
  async read(ids: string[]) {
    const batches: Promise<Network>[] = [];
    for (let i = 0; i < ids.length; i += 1000) {
      batches.push(this.call<Network>("post", "/timeline/", { action: "read", ids: ids.slice(i, i + 1000) }));
    }
    return Promise.all(batches);
  }

  link(action: "link" | "unlink", edge: Edge) {
    return this.call<{ edge: Edge }>("post", "/timeline/", { action, ...edge });
  }

  move(action: "preview" | "move", move: Move, cascade?: string) {
    return this.call<Impact>("post", "/timeline/", { action, ...move, cascade });
  }
}

export const timeline = new TimelineService();
