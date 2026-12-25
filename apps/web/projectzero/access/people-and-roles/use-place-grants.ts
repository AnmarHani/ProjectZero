// SPDX-License-Identifier: AGPL-3.0-only

import useSWR, { useSWRConfig } from "swr";
import { useUser } from "@/hooks/store/user";
import { useReloadAccess } from "@/projectzero/store/use-access";
import { grantsService } from "./grants.service";
import { placeCacheKey, placeOf } from "./helpers";
import type { TPlaceTarget } from "./helpers";

export const GRANTS_KEY = "pz-people-and-roles";

/** Loads "People and roles" for one place and refreshes menus/tree when grants change. */
export function usePlaceGrants(target: TPlaceTarget, onChanged?: () => Promise<unknown> | void) {
  const { data: currentUser } = useUser();
  const { mutate: mutateAll } = useSWRConfig();
  const reloadOwn = useReloadAccess();
  const place = placeOf(target);
  const key = currentUser ? [GRANTS_KEY, currentUser.id, placeCacheKey(target)] : null;

  const { data, error, mutate, isLoading } = useSWR(key, () => grantsService.list(place));

  const reload = async () => {
    await Promise.all([
      mutate(),
      reloadOwn(),
      mutateAll((entry) => Array.isArray(entry) && entry[0] === GRANTS_KEY),
      onChanged?.(),
    ]);
  };

  return { data, error, isLoading, reload, retry: () => void mutate() };
}
