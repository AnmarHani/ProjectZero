// SPDX-License-Identifier: AGPL-3.0-only

import useSWR, { unstable_serialize, useSWRConfig } from "swr";
import type { Key, ScopedMutator } from "swr";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "./dashboard.service";
import { quickParams } from "./quick";
import { useQuick } from "./quick-context";
import type { TCard, TCardResult, TFilterTree } from "./types";

const NO_FILTERS: TFilterTree = {};
const KEY = "pz-dashboard-card";

// Use SWR's normal revalidation so only mounted cards fetch, with their own filters, month and error handling.
// A widget can also appear in text. Mark the key once so either subscriber can perform the refresh.
const pending = new Set<{ mutate: ScopedMutator; keys: Set<string> }>();

async function refreshMatching(
  mutate: ScopedMutator,
  target: readonly [typeof KEY, ...unknown[]] | ((key: Key) => boolean)
) {
  const batch = { mutate, keys: new Set<string>() };
  pending.add(batch);
  try {
    if (typeof target !== "function") {
      batch.keys.add(unstable_serialize(target));
      return await mutate(target);
    }
    return await mutate((key) => {
      if (!target(key)) return false;
      batch.keys.add(unstable_serialize(key));
      return true;
    });
  } finally {
    pending.delete(batch);
  }
}

function takeRefresh(mutate: ScopedMutator, key: Key) {
  for (const batch of pending) {
    if (batch.mutate === mutate && batch.keys.delete(unstable_serialize(key))) return true;
  }
  return false;
}

/**
 * The numbers of one card. Every card asks on its own, all at once, so a slow one holds up no other. A text card asks
 * nothing. On a new answer the last one stays until it arrives.
 */
export function useCardData(
  dashboardId: string,
  card: TCard,
  visitFilters: TFilterTree = NO_FILTERS,
  enabled = true,
  savedFilters: TFilterTree = NO_FILTERS,
  keepPreviousData = true,
  month?: string
) {
  const { data: user } = useUser();
  const { mutate } = useSWRConfig();
  const quick = useQuick();
  const asks = enabled && !!user && card.kind !== "text" && String(card.kind) !== "group";
  const key =
    asks &&
    ([
      KEY,
      user.id,
      dashboardId,
      card.id,
      card.version,
      JSON.stringify(visitFilters),
      JSON.stringify(savedFilters),
      JSON.stringify(quickParams(quick)),
      month,
    ] as const);
  const query = useSWR<TCardResult, TPzError>(
    key,
    () =>
      dashboardService.cardData(dashboardId, card.id, visitFilters, {
        month,
        quick,
        refresh: takeRefresh(mutate, key),
      }),
    { keepPreviousData, revalidateOnFocus: false, shouldRetryOnError: false }
  );
  const refresh = () => (key ? refreshMatching(mutate, key) : Promise.resolve());
  return { data: query.data, error: query.error, isValidating: query.isValidating, refresh };
}

/** Asks every card of the dashboard again. */
export function useRefreshCards(dashboardId: string) {
  const { mutate } = useSWRConfig();
  const { data: user } = useUser();
  return () =>
    refreshMatching(
      mutate,
      (key) => !!user && Array.isArray(key) && key[0] === KEY && key[1] === user.id && key[2] === dashboardId
    );
}
