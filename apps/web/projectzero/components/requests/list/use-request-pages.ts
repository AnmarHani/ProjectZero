// SPDX-License-Identifier: AGPL-3.0-only

import useSWRInfinite from "swr/infinite";
import { useUser } from "@/hooks/store/user";
import type { TRequestPage } from "../types";

const rowsOf = <TRow>(pages?: TRequestPage<TRow>[]) => pages?.flatMap(({ results }) => results);

/** A list of requests for the signed-in person, a page at a time. `name` tells the lists apart. */
export function useRequestPages<TRow>(name: string, load: (cursor: string) => Promise<TRequestPage<TRow>>) {
  const { data: currentUser } = useUser();
  const { data, error, size, setSize, mutate } = useSWRInfinite(
    (_index: number, previous: TRequestPage<TRow> | null) =>
      currentUser && previous?.next_cursor !== null
        ? ["pz-request-list", currentUser.id, name, previous?.next_cursor ?? "0"]
        : null,
    ([, , , cursor]: string[]) => load(cursor),
    { revalidateAll: true }
  );
  return {
    rows: rowsOf(data),
    error,
    /** Gives what is there now. */
    reload: async () => rowsOf(await mutate()),
    hasMore: !!data?.at(-1)?.next_cursor,
    isLoadingMore: !!data && data.length < size,
    loadMore: () => setSize(size + 1),
  };
}
