// SPDX-License-Identifier: AGPL-3.0-only

import { runInAction } from "mobx";
import type { TSticky } from "@plane/types";
import { UNSENT } from "@/projectzero/unsent";

type TPlace = {
  /** Plane's store, which holds the stickies. */
  stickies: () => Record<string, TSticky>;
  person: () => string | undefined;
  /** A sticky that floated belongs to the list again. */
  onUnpinned: (sticky: TSticky) => void;
  onDeleted: (id: string) => void;
};
/** Without `updates`, the sticky is gone. */
type TNews = { id: string; person: string | undefined; updates?: Partial<TSticky> };

/**
 * Stands between Plane's sticky store and the server, so that no text is lost. What is typed is kept in the tab until
 * it is saved. One sticky is saved once at a time and in order, and an older answer never replaces what was changed
 * since it was asked for. The other tabs of this browser learn of every change.
 */
export class StickyKeeper {
  private saving = new Map<string, Promise<unknown>>();
  /** When a sticky was last changed here: `Infinity` while that is not saved yet. */
  private changed = new Map<string, number>();
  /** The stickies as the server has them. */
  private saved = new Map<string, Partial<TSticky>>();
  private tabs = typeof BroadcastChannel === "undefined" ? undefined : new BroadcastChannel("pz-stickies");

  constructor(private place: TPlace) {
    this.tabs?.addEventListener("message", ({ data }: MessageEvent<TNews>) => this.hear(data));
  }

  forget(): void {
    this.saving.clear();
    this.changed.clear();
    this.saved.clear();
  }

  private get unsent() {
    return `${UNSENT}sticky:${this.place.person()}:`;
  }
  /** What was typed and never saved, by sticky. */
  texts(): [id: string, html: string][] {
    return Object.keys(sessionStorage)
      .filter((name) => name.startsWith(this.unsent))
      .map((name) => [name.slice(this.unsent.length), sessionStorage.getItem(name) ?? ""]);
  }

  /** Whether an answer that was asked for at that time knows of the last change. */
  knows(id: string, asked: number): boolean {
    return (this.changed.get(id) ?? 0) <= asked;
  }

  /** A sticky as the server answered it. */
  take(sticky: TSticky, asked: number): void {
    const { id } = sticky;
    if (!this.knows(id, asked)) return;
    this.saved.set(id, sticky);
    const ours = this.place.stickies()[id];
    const unsent = sessionStorage.getItem(this.unsent + id);
    const isSameText = !!ours && ours.updated_at === sticky.updated_at;
    const description_html = unsent ?? (isSameText ? ours.description_html : sticky.description_html);
    this.set(id, { ...sticky, description_html });
  }

  /** Changes what is shown. The same object stays, because an editor may be open on it. */
  set(id: string, values: Partial<TSticky>): void {
    runInAction(() => {
      const stickies = this.place.stickies();
      const floated = !!stickies[id]?.pin;
      if (stickies[id]) Object.assign(stickies[id], values);
      else stickies[id] = values as TSticky;
      if (floated && !stickies[id].pin) this.place.onUnpinned(stickies[id]);
    });
  }

  /** It is kept at once, and sent when the person stops for a moment. */
  type(id: string, html: string): void {
    if (!this.place.stickies()[id]) return;
    this.changed.set(id, Infinity);
    sessionStorage.setItem(this.unsent + id, html);
    this.set(id, { description_html: html });
  }

  /** Sends a change after the ones before it, unless the server has it already. If it is refused, everything but the
   * text goes back. */
  async save(id: string, updates: Partial<TSticky>, send: () => Promise<Partial<TSticky> | undefined>): Promise<void> {
    this.changed.set(id, Infinity);
    const before = this.saving.get(id) ?? Promise.resolve();
    const isSaved = () =>
      Object.entries(updates).every(([name, value]) => this.saved.get(id)?.[name as keyof TSticky] === value);
    const go = () => (isSaved() ? Promise.resolve(undefined) : send());
    const mine = before.then(go, go);
    this.saving.set(id, mine);
    try {
      const news = { ...updates, updated_at: (await mine)?.updated_at ?? this.saved.get(id)?.updated_at };
      this.saved.set(id, { ...this.saved.get(id), ...news });
      if (this.place.stickies()[id]) this.set(id, { updated_at: news.updated_at });
      if (sessionStorage.getItem(this.unsent + id) === updates.description_html)
        sessionStorage.removeItem(this.unsent + id);
      this.tell(id, news);
    } catch (error) {
      const saved = this.saved.get(id);
      if (this.saving.get(id) === mine && saved && this.place.stickies()[id]) {
        const { description_html: _text, ...others } = updates;
        this.set(id, pickFrom(saved, Object.keys(others)));
      }
      throw error;
    } finally {
      if (this.saving.get(id) === mine) {
        this.saving.delete(id);
        if (sessionStorage.getItem(this.unsent + id) === null) this.changed.set(id, performance.now());
      }
    }
  }

  /** The other tabs show the change, or that the sticky is gone. */
  tell(id: string, updates?: Partial<TSticky>): void {
    if (!updates) sessionStorage.removeItem(this.unsent + id);
    // What MobX watches cannot be sent as it is.
    this.tabs?.postMessage(JSON.parse(JSON.stringify({ id, person: this.place.person(), updates })));
  }

  private hear({ id, person, updates }: TNews): void {
    const stickies = this.place.stickies();
    if (!stickies[id] || person !== this.place.person()) return;
    if (!updates) return this.place.onDeleted(id);
    // What is changed here at this moment is the last change, and is sent next.
    if (!this.knows(id, performance.now())) return;
    this.changed.set(id, performance.now());
    this.saved.set(id, { ...this.saved.get(id), ...updates });
    this.set(id, updates);
  }
}

const pickFrom = (saved: Partial<TSticky>, names: string[]): Partial<TSticky> =>
  Object.fromEntries(names.map((name) => [name, saved[name as keyof TSticky]]));
