// SPDX-License-Identifier: AGPL-3.0-only

import { store } from "@/lib/store-context";

// Stands in until the window knows request types (TK-110).
export const openNewRequest = (_options?: { typeId?: string; requestId?: string }): void =>
  store.commandPalette.toggleCreateIssueModal(true);
