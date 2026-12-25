// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TRequestTypeChange } from "@/projectzero/services/request-type.service";

export type TTypeChange = Pick<TRequestTypeChange, "name" | "icon" | "draft" | "admins_can_read">;

/**
 * Changes that are visible in the editor but not on the server yet. The draft is sent as a whole, so after
 * the first translation arrives, every write waits for review, even edits made by hand on another tab.
 */
export class DraftChanges {
  fields: TTypeChange = {};
  reviewing = false;
  private edited = false;

  get pending() {
    return Object.keys(this.fields).length > 0;
  }

  add(change: TTypeChange, proposal = false) {
    this.reviewing ||= proposal;
    this.edited ||= !proposal;
    this.fields = { ...this.fields, ...change };
  }

  /** Check here, when a queued save actually runs, even if the timer fired before translation started. */
  take() {
    if (this.reviewing || !this.pending) return;
    const send = this.fields;
    this.fields = {};
    this.edited = false;
    return send;
  }

  /** Undo has already cleared the proposals in the editor. With no manual edits there is nothing to save. */
  finishReview(keep: boolean) {
    if (!keep && !this.edited) this.fields = {};
    this.reviewing = false;
  }

  /** A save started before a proposal arrived may fail after it. Never replace newer edits or end review. */
  retry(send: TTypeChange) {
    this.edited = true;
    this.fields = { ...send, ...this.fields };
  }
}
