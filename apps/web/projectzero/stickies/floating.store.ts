// SPDX-License-Identifier: AGPL-3.0-only

import { isEqual, partition, sortBy } from "lodash-es";
import { makeAutoObservable, runInAction } from "mobx";
import { API_BASE_URL } from "@plane/constants";
import type { TSticky, TStickyPin } from "@plane/types";
import { StickyService } from "@/services/sticky.service";
import type { CoreRootStore } from "@/store/root.store";
import { StickyKeeper } from "./keeper";
import { boxOf, inside, shareOf, uncovered } from "./place";
import type { TSize } from "./place";

export type TFloating = TSticky & { pin: TStickyPin };

/** The server takes no more than these (`projectzero/items/sticky_pins.py`). */
export const MOST_PINNED = 10;
/** Below this width nothing floats, and pinned stickies stand first in the list. */
const LEAST_WIDTH = 768;
const FIRST_SIZE: TSize = { width: 280, height: 240 };

const isFloating = (sticky: TSticky | undefined): sticky is TFloating => !!sticky?.pin;
const inOrder = (stickies: TSticky[]) => sortBy(stickies, ({ sort_order }) => -(sort_order ?? 0));

/** The stickies that float over every page. Plane's store holds them, together with all others. */
export class FloatingStickies {
  keeper: StickyKeeper;
  /** The window. */
  area: TSize = { width: 0, height: 0 };
  /** For this browser, until they are shown again. */
  isHidden = false;
  hasFailed = false;
  /** Read out to people who cannot see where a sticky went. */
  said = "";
  /** The last move or fold that was not saved, and why, in the words of the server. */
  refusal: { reason: string } | null = null;
  /** The sticky that was pinned here just now. The focus goes with it. */
  justPinned: string | null = null;
  /** The sticky that was asked for just now and is still empty. The cursor goes into it. */
  toWrite: string | null = null;

  private slug = "";
  private timers = new Map<string, number>();
  private service = new StickyService();

  constructor(private root: CoreRootStore) {
    this.keeper = new StickyKeeper({
      stickies: () => root.stickyStore.stickies,
      person: () => root.user.data?.id,
      onUnpinned: (sticky) => this.backToList(sticky),
      onDeleted: (id) => this.forget(id),
    });
    // Functions, not computed values: those would go on watching the store of the person who was signed in before.
    makeAutoObservable<this, "root" | "slug" | "timers" | "service">(
      this,
      {
        keeper: false,
        justPinned: false,
        root: false,
        slug: false,
        timers: false,
        service: false,
        all: false,
        shown: false,
        listed: false,
      },
      { autoBind: true }
    );
  }

  get hasRoom(): boolean {
    return this.area.width >= LEAST_WIDTH;
  }
  all(): TFloating[] {
    return sortBy(Object.values(this.root.stickyStore.stickies).filter(isFloating), "id");
  }
  shown(): TFloating[] {
    return this.hasRoom && !this.isHidden ? this.all() : [];
  }
  /** What the list shows of the stickies that were loaded for it. A search finds the floating ones too. */
  listed(loaded: (TSticky | undefined)[]): string[] {
    const known = loaded.filter((sticky): sticky is TSticky => !!sticky);
    const [pinned, others] = partition(known, isFloating);
    let shown = [...new Set([...inOrder([...this.all(), ...pinned]), ...inOrder(others)])];
    if (this.root.stickyStore.searchQuery) shown = inOrder(known);
    else if (this.hasRoom) shown = inOrder(others);
    return shown.map(({ id }) => id);
  }

  measure(): void {
    this.area = { width: window.innerWidth, height: window.innerHeight };
  }

  private get nameOfHidden() {
    return `pz-stickies-hidden:${this.root.user.data?.id}`;
  }
  /** Another tab may have hidden them. */
  readHidden(): void {
    this.isHidden = localStorage.getItem(this.nameOfHidden) !== null;
  }
  setHidden(isHidden: boolean): void {
    if (isHidden) localStorage.setItem(this.nameOfHidden, "1");
    else localStorage.removeItem(this.nameOfHidden);
    this.isHidden = isHidden;
  }

  /** Signing out takes them off the screen at once. */
  reset(): void {
    this.timers.forEach((timer) => clearTimeout(timer));
    this.timers.clear();
    this.keeper.forget();
    this.root.stickyStore.stickies = {};
    this.root.stickyStore.workspaceStickies = {};
    this.isHidden = false;
    this.hasFailed = false;
    this.said = "";
    this.refusal = null;
  }

  async load(slug: string): Promise<void> {
    this.slug = slug;
    this.readHidden();
    const { stickyStore } = this.root;
    const asked = performance.now();
    try {
      const { results } = await this.service.getStickies(slug, `${MOST_PINNED}:0:0`, undefined, MOST_PINNED, true);
      if (stickyStore !== this.root.stickyStore) return;
      runInAction(() => {
        this.hasFailed = false;
        results.forEach((sticky) => this.keeper.take(sticky, asked));
        // Taken back to the list on another computer.
        this.all()
          .filter(({ id }) => this.keeper.knows(id, asked) && !results.some((sticky) => sticky.id === id))
          .forEach(({ id }) => this.keeper.set(id, { pin: null }));
      });
    } catch {
      runInAction(() => (this.hasFailed = true));
    }
    this.resend();
  }

  /** What was typed before the connection was lost or the page was closed. It is tried again with every load. */
  private resend(): void {
    for (const [id, description_html] of this.keeper.texts())
      this.keeper
        .save(id, { description_html }, () => this.service.updateSticky(this.slug, id, { description_html }))
        .catch(() => undefined);
  }
  /** The page closes, and what was typed in the last moment still goes out. */
  sendLast(): void {
    for (const [id, description_html] of this.keeper.texts())
      void fetch(`${API_BASE_URL}/api/workspaces/${this.slug}/stickies/${id}/`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ description_html }),
        credentials: "include",
        keepalive: true,
      }).catch(() => undefined);
  }

  /** Puts the cursor into this sticky. */
  write(id: string | null): void {
    this.toWrite = id;
  }

  /** Lets it float where its card was. */
  pin(id: string, card?: DOMRect): void {
    const others = this.all().map(({ pin }) => boxOf(pin, this.area));
    const box =
      card && this.hasRoom
        ? inside({ left: card.left, top: card.top, width: card.width, height: card.height }, this.area)
        : uncovered({ left: this.area.width, top: 0, ...FIRST_SIZE }, others, this.area);
    const { x, y } = shareOf(box, this.area);
    this.justPinned = id;
    if (this.isHidden) this.setHidden(false);
    void this.change(id, { x, y, width: Math.round(box.width), height: Math.round(box.height), folded: false });
  }

  unpin(id: string): Promise<void> {
    clearTimeout(this.timers.get(id));
    if (!this.root.stickyStore.stickies[id]?.pin) return Promise.resolve();
    this.keeper.set(id, { pin: null });
    return this.send(id);
  }
  unpinAll(): void {
    this.all().forEach(({ id }) => void this.unpin(id));
  }

  /** Puts it somewhere else, changes its size or folds it, and puts it on top. It is saved after `delay` milliseconds,
   * when more may follow. */
  change(id: string, values: Partial<TStickyPin>, delay = 0): Promise<void> {
    const sticky = this.root.stickyStore.stickies[id];
    clearTimeout(this.timers.get(id));
    if (!sticky) return Promise.resolve();
    this.keeper.set(id, { pin: { ...(sticky.pin as TStickyPin), ...values, order: this.orderOnTop(id) } });
    if (!delay) return this.send(id);
    this.timers.set(
      id,
      window.setTimeout(() => sticky.pin && void this.change(id, {}), delay)
    );
    return Promise.resolve();
  }
  /** The one that was touched last is on top. */
  raise(id: string): void {
    const { pin } = this.root.stickyStore.stickies[id] ?? {};
    if (pin && pin.order < this.orderOnTop(id)) void this.change(id, {}, 1000);
  }
  /** It is being moved, and is saved when that ends. */
  hold(id: string): void {
    clearTimeout(this.timers.get(id));
  }
  private orderOnTop(id: string): number {
    return 1 + Math.max(0, ...this.all().map((sticky) => (sticky.id === id ? 0 : sticky.pin.order)));
  }

  say(text: string): void {
    this.said = text;
  }

  private async send(id: string): Promise<void> {
    const { stickyStore } = this.root;
    const sent = stickyStore.stickies[id]?.pin ?? null;
    try {
      await stickyStore.updateSticky(this.slug, id, { pin: sent });
    } catch (error) {
      const now = stickyStore.stickies[id]?.pin ?? null;
      // Nobody needs to hear that a sticky is not on top.
      if (isEqual({ ...sent, order: 0 }, { ...now, order: 0 })) return;
      const { error: reason } = ((error as Error).cause ?? {}) as { error?: unknown };
      runInAction(() => (this.refusal = { reason: typeof reason === "string" ? reason : "" }));
    }
  }

  /** Deleted in another tab. */
  private forget(id: string): void {
    const { workspaceStickies, stickies } = this.root.stickyStore;
    if (workspaceStickies[this.slug])
      workspaceStickies[this.slug] = workspaceStickies[this.slug].filter((other) => other !== id);
    delete stickies[id];
  }
  /** To its old place there, unless that is on a page which is not loaded yet. */
  private backToList({ id, sort_order }: TSticky): void {
    const { workspaceStickies, stickies, paginationInfo, searchQuery } = this.root.stickyStore;
    const loaded = workspaceStickies[this.slug];
    if (!loaded || loaded.includes(id) || searchQuery) return;
    const last = Math.min(...loaded.map((other) => stickies[other]?.sort_order ?? Infinity));
    if (!paginationInfo?.next_page_results || (sort_order ?? 0) >= last) workspaceStickies[this.slug] = [...loaded, id];
  }
}
