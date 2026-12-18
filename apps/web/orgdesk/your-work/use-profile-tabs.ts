// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { PROFILE_ADMINS_TAB, PROFILE_VIEWER_TAB } from "@plane/constants";
import { useUser } from "@/hooks/store/user";
import type { TWorkTab } from "@/orgdesk/components/requests/types";
import { TIME_KEYS, timeService } from "@/orgdesk/services/time.service";
import { useWorkTabs } from "./use-work-tabs";

type TProfileTab = (typeof PROFILE_VIEWER_TAB)[number] & {
  count?: number | null;
  /** It is in the menu "More", and stands in the row only while it is open. */
  isInMore?: boolean;
};

const tab = (key: string, i18n_label: string) => ({ key, route: key, i18n_label, selected: `/${key}/` });

export const OVERVIEW: TProfileTab = { ...PROFILE_VIEWER_TAB[0], i18n_label: "od-your-work:tab.overview" };
export const PERSONAL_TASKS = tab("personal-tasks", "od-personal:tab");
export const REQUEST_TABS: Record<TWorkTab["key"], TProfileTab> = {
  requests: tab("requests", "od-requests:tab.requests"),
  "to-resolve": tab("to-resolve", "od-requests:tab.to_resolve"),
  approvals: tab("approvals", "od-requests:tab.approvals"),
};
export const DRAFTS = tab("drafts", "od-your-work:tab.drafts");
export const TIME = tab("time", "od-time:tab");
const ASSIGNED = tab("assigned", "od-your-work:tab.assigned");
const OTHERS = PROFILE_ADMINS_TAB.filter(({ key }) => key !== ASSIGNED.key);

/** The tabs of "Your work". Another person's page has Plane's own, and nothing of what is only that person's. */
export function useProfileTabs(userId: string | undefined, isAuthorized: boolean): TProfileTab[] {
  const { data: currentUser } = useUser();
  const { tabs } = useWorkTabs();
  // The top bar asks for the same, so this is no extra call. Only one who logs time, or has, sees the tab.
  const { data: timer } = useSWR(currentUser ? TIME_KEYS.timer : null, () => timeService.timer(), {
    shouldRetryOnError: false,
  });
  if (currentUser?.id !== userId) return [...PROFILE_VIEWER_TAB, ...(isAuthorized ? PROFILE_ADMINS_TAB : [])];
  return [
    OVERVIEW,
    ...(isAuthorized ? [ASSIGNED] : []),
    PERSONAL_TASKS,
    ...tabs.map(({ key, count }) => Object.assign({ count }, REQUEST_TABS[key])),
    DRAFTS,
    ...(timer?.can_log ? [TIME] : []),
    ...(isAuthorized ? OTHERS.map((other) => Object.assign({ isInMore: true }, other)) : []),
  ];
}
