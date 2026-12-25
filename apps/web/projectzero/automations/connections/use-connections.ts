// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { Connection } from "../model";
import { automation } from "../service";

/** The accounts at other services that the reader may use, what kinds there are, and where new ones can be kept. */
export function useConnections(isNeeded = true) {
  const { data: user } = useUser();
  const { currentLocale } = useTranslation();
  const { data, error, mutate } = useSWR(
    user && isNeeded ? ["pz-automation-connections", user.id, currentLocale] : null,
    automation.connections,
    { shouldRetryOnError: false }
  );
  return {
    data,
    error: error as unknown,
    reload: () => mutate(),
    /** Puts one that was made, changed or checked into the list. */
    keep: (row: Connection) =>
      mutate(
        (known) => {
          if (!known) return known;
          const isNew = !known.results.some(({ id }) => id === row.id);
          const results = isNew
            ? [...known.results, row]
            : known.results.map((each) => (each.id === row.id ? row : each));
          return { ...known, results };
        },
        { revalidate: false }
      ),
  };
}
