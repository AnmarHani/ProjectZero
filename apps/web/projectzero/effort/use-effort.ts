// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { effortService } from "./effort.service";
import { effortParts } from "./text";

/** The estimate of an item and the time logged on it. */
export function useEffort(issueId?: string) {
  const { data: user } = useUser();
  return useSWR(user && issueId ? ["pz-effort", user.id, issueId] : null, () => effortService.item(issueId!), {
    shouldRetryOnError: false,
  });
}

export function useMinutesADay() {
  return useSWR("pz-minutes-a-day", effortService.minutesADay, { revalidateOnFocus: false }).data;
}

/** Writes minutes as "1d 2h", with the days of the organization's calendar. */
export function useEffortText() {
  const { t } = useTranslation();
  return (minutes: number, minutesADay: number) =>
    effortParts(minutes, minutesADay)
      .map(([unit, count]) => t(`pz-effort:${unit}`, { count }))
      .join(" ") || t("pz-effort:h", { count: 0 });
}
