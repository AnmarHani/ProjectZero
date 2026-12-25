// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useSearchParams } from "react-router";
import useSWRInfinite from "swr/infinite";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { departmentRequests } from "./department-requests.service";
import type { TPage } from "./department-requests.service";
import { settings } from "./groups";

export function useRequests(department?: string) {
  const { data: user } = useUser();
  const [params, setParams] = useSearchParams();
  const { filter, type, team, group } = settings(params);
  const { data, error, mutate, size, setSize } = useSWRInfinite<TPage, TPzError>(
    (_index, previous: TPage | null) =>
      user && department && previous?.next_cursor !== null
        ? ["pz-request-department", user.id, department, filter, type, team, previous?.next_cursor ?? "0"]
        : null,
    ([, , id, , , , cursor]: string[]) => departmentRequests.list(id, filter, type, team, cursor),
    { revalidateAll: true, shouldRetryOnError: (failure) => failure.code !== "not_found" }
  );

  const choose = (key: string, value?: string) =>
    setParams((current) => {
      if (value) current.set(key, value);
      else current.delete(key);
      return current;
    });

  return {
    filter,
    type,
    team,
    group,
    choose,
    error,
    retry: mutate,
    clear: () => setParams(group === "status" ? {} : { group }),
    counts: data?.[0]?.counts,
    statuses: data?.[0]?.statuses ?? [],
    rows: data?.flatMap((page) => page.results),
    more: {
      hasMore: !!data?.at(-1)?.next_cursor,
      isLoadingMore: !!data && data.length < size,
      loadMore: () => setSize(size + 1),
    },
  };
}
