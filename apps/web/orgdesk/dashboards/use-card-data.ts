// SPDX-License-Identifier: AGPL-3.0-only

import useSWR, { useSWRConfig } from "swr";
import { useUser } from "@/hooks/store/user";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { dashboardService } from "./dashboard.service";
import type { TCard, TCardResult, TFilterTree } from "./types";

const NO_FILTERS: TFilterTree = {};
const KEY = "od-dashboard-card";

/**
 * The numbers of one card. Every card asks on its own, all at once, so a slow one holds up no other. A text card asks
 * nothing. On a new answer the last one stays until it arrives.
 */
export function useCardData(dashboardId: string, card: TCard, visitFilters: TFilterTree = NO_FILTERS) {
  const { data: user } = useUser();
  const asks = !!user && card.kind !== "text";
  return useSWR<TCardResult, TOdError>(
    asks && [KEY, user.id, dashboardId, card.id, card.version, JSON.stringify(visitFilters)],
    () => dashboardService.cardData(dashboardId, card.id, visitFilters),
    { keepPreviousData: true, revalidateOnFocus: false, shouldRetryOnError: false }
  );
}

/** Asks every card of the dashboard again. */
export function useRefreshCards(dashboardId: string) {
  const { mutate } = useSWRConfig();
  return () => mutate((key) => Array.isArray(key) && key[0] === KEY && key[2] === dashboardId);
}
