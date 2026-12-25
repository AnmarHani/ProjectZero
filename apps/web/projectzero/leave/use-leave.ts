// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import useSWR, { useSWRConfig } from "swr";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { dateText } from "@/projectzero/i18n/dates";
import { leaveService } from "./leave.service";

/** The leave of the signed-in person, or of somebody else for whoever manages people. */
export function useLeave(userId?: string) {
  const { data: currentUser } = useUser();
  return useSWR(currentUser ? ["pz-leave", currentUser.id, userId ?? "me"] : null, () => leaveService.load(userId));
}

/** After a leave was changed: who is away, and what waits for whom, may be different. */
export function useReloadLeave() {
  const { mutate } = useSWRConfig();
  return () => mutate((key) => Array.isArray(key) && ["pz-leave", "pz-away", "pz-request-tabs"].includes(key[0]));
}

/** "Away until 4 Jan" for whoever is away today, wherever somebody is chosen. */
export function useAwayText() {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const { data } = useSWR(currentUser ? ["pz-away", currentUser.id] : null, leaveService.away, {
    revalidateOnFocus: false,
    dedupingInterval: 5 * 60_000,
  });
  // The same function until somebody leaves or is back, because lists of people load again when it changes.
  return useMemo(() => {
    const until = new Map(data?.results.map((one) => [one.id, one.until]));
    return (userId: string | undefined): string | undefined => {
      const day = userId && until.get(userId);
      return day ? t("pz-leave:away_until", { date: dateText(day, currentLocale) }) : undefined;
    };
  }, [data, t, currentLocale]);
}
