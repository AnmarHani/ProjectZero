// SPDX-License-Identifier: AGPL-3.0-only

import { makeAutoObservable, observable } from "mobx";

/** What the panel shows: where one starts, an article, or the message to the support. */
export type THelpView = "start" | "contact" | { article: string };

/** The help beside the page. Anything in the app can open it with an article. */
export class HelpStore {
  isOpen = false;
  /** The way here, so that Back works. The last one is shown. */
  private trail: THelpView[] = ["start"];

  constructor() {
    makeAutoObservable<this, "trail">(this, { trail: observable.ref }, { autoBind: true });
  }

  get view(): THelpView {
    return this.trail.at(-1)!;
  }
  get canGoBack() {
    return this.trail.length > 1;
  }

  /** Without a view it opens where one starts. */
  open(view: THelpView = "start") {
    this.trail = view === "start" ? ["start"] : ["start", view];
    this.isOpen = true;
  }
  go(view: THelpView) {
    this.trail = [...this.trail, view];
  }
  back() {
    if (this.canGoBack) this.trail = this.trail.slice(0, -1);
  }
  close() {
    this.isOpen = false;
  }
}
