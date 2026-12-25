// SPDX-License-Identifier: AGPL-3.0-only

import { store } from "@/lib/store-context";

export type TOpening = {
  typeId?: string;
  requestId?: string;
  /** It was sent back, and is sent again. */
  isAgain?: boolean;
};

let opening: TOpening | null = null;

/**
 * Open Plane's New work item window on a request type, or on a request with its title and answers. Without either, it
 * opens with the list to choose from.
 */
export function openNewRequest(wanted: TOpening = {}): void {
  opening = wanted;
  store.commandPalette.toggleCreateIssueModal(true);
}

/** What the window was asked to open on. Null when it was opened by a button of Plane. */
export const currentOpening = () => opening;

export const forgetOpening = () => {
  opening = null;
};
