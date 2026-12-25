// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TMadeFrom, TTemplateKind } from "../../services/template.service";

const asked = { work_item: "work_items", cycle: "cycles", project: "projects" } as const;
type Batch = Partial<Record<(typeof asked)[TTemplateKind], string[]>>;
type Request = { kind: TTemplateKind; id: string; resolve: (value: TMadeFrom | null) => void };
type Fetch = (batch: Batch) => Promise<{ made: Record<string, TMadeFrom> }>;

/** Coalesce the reads that mount together. SWR owns freshness and the cache for each reader. */
export class MadeFromStore {
  private queue: Request[] = [];
  private timer?: ReturnType<typeof setTimeout>;
  private generation = 0;
  constructor(private fetch: Fetch) {}
  read = (kind: TTemplateKind, id: string) =>
    new Promise<TMadeFrom | null>((resolve) => {
      this.queue.push({ kind, id, resolve });
      this.timer ??= setTimeout(this.flush, 50);
    });
  private flush = () => {
    this.timer = undefined;
    const generation = this.generation;
    while (this.queue.length) {
      const entries = this.queue.splice(0, 200);
      const batch: Batch = {};
      for (const entry of entries) (batch[asked[entry.kind]] ??= []).push(entry.id);
      void this.fetch(batch)
        .then(({ made }) =>
          entries.forEach((entry) => entry.resolve(generation === this.generation ? (made[entry.id] ?? null) : null))
        )
        .catch(() => entries.forEach((entry) => entry.resolve(null)));
    }
  };
  reset() {
    this.generation++;
    clearTimeout(this.timer);
    this.timer = undefined;
    this.queue.splice(0).forEach((entry) => entry.resolve(null));
  }
}
