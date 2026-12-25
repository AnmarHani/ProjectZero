// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TRun, TUse } from "../../services/template.service";

type Listener = (latest: TRun | null) => void;
type Watch = { listeners: Set<Listener>; timer?: ReturnType<typeof setTimeout> };

/** One request per run at a time, shared by any open views. A transient failure does not end observation. */
export class TemplateRunsStore {
  /** Carried across one navigation only, never in the URL or local storage. */
  opening?: { id: string; body: TUse };
  private open = new Map<string, Watch>();
  constructor(private read: (id: string) => Promise<TRun>) {}

  watch(id: string, listener: Listener) {
    const current = this.open.get(id);
    const watch: Watch = current ?? { listeners: new Set() };
    watch.listeners.add(listener);
    if (!current) {
      this.open.set(id, watch);
      const poll = async () => {
        const latest = await this.read(id).catch(() => null);
        if (this.open.get(id) !== watch) return;
        watch.listeners.forEach((receive) => receive(latest));
        if (latest && latest.state !== "running" && latest.state !== "queued") this.open.delete(id);
        else if (this.open.get(id) === watch) watch.timer = setTimeout(poll, 2000);
      };
      watch.timer = setTimeout(poll, 2000);
    }
    return () => {
      watch.listeners.delete(listener);
      if (!watch.listeners.size && this.open.get(id) === watch) {
        clearTimeout(watch.timer);
        this.open.delete(id);
      }
    };
  }

  reset() {
    this.opening = undefined;
    for (const watch of this.open.values()) clearTimeout(watch.timer);
    this.open.clear();
  }
}
