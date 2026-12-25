/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** Only a refused or missing view warrants removing the last accepted copy. */
export function isClosedView(error: unknown): boolean {
  const status = (error as { response?: { status?: number } } | undefined)?.response?.status;
  return status === 403 || status === 404;
}

/** A failed filter fetch must never start the item query or leave the route loading. */
export async function loadViewItems(
  setLoading: (loading: boolean) => void,
  loadFilters: () => Promise<void>,
  loadItems: () => Promise<unknown>
) {
  setLoading(true);
  try {
    await loadFilters();
    await loadItems();
    return true;
  } finally {
    setLoading(false);
  }
}
