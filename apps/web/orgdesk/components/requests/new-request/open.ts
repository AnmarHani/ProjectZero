// SPDX-License-Identifier: AGPL-3.0-only

import { store } from "@/lib/store-context";

type TOpening = { typeId?: string; requestId?: string };

let opening: TOpening | null = null;

/**
 * Open Plane's New work item window on a request type, or on a draft with its title and answers. Without either, it
 * opens with the list to choose from.
 */
export function openNewRequest({ typeId, requestId }: TOpening = {}): void {
  opening = { typeId, requestId };
  store.commandPalette.toggleCreateIssueModal(true);
}

/** What the window was asked to open on. Null when it was opened by a button of Plane. */
export const currentOpening = () => opening;

export const forgetOpening = () => {
  opening = null;
};
