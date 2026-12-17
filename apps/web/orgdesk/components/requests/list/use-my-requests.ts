// SPDX-License-Identifier: AGPL-3.0-only

import useSWRInfinite from "swr/infinite";
import { useUser } from "@/hooks/store/user";
import { requestService } from "@/orgdesk/services/request.service";
import type { TRequestPage } from "../types";

/** What the signed-in person asked for, a page at a time. */
export function useMyRequests() {
  const { data: currentUser } = useUser();
  const { data, error, size, setSize, mutate } = useSWRInfinite(
    (_index: number, previous: TRequestPage | null) =>
      currentUser && previous?.next_cursor !== null
        ? ["od-request-list", currentUser.id, previous?.next_cursor ?? "0"]
        : null,
    ([, , cursor]: string[]) => requestService.mine(cursor),
    { revalidateAll: true }
  );
  return {
    requests: data?.flatMap(({ results }) => results),
    error,
    retry: () => mutate(),
    hasMore: !!data?.at(-1)?.next_cursor,
    isLoadingMore: !!data && data.length < size,
    loadMore: () => setSize(size + 1),
  };
}
