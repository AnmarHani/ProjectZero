// SPDX-License-Identifier: AGPL-3.0-only

import { PROFILE_ADMINS_TAB, PROFILE_VIEWER_TAB } from "@plane/constants";
import { useUser } from "@/hooks/store/user";
import type { TWorkTab } from "@/orgdesk/components/requests/types";
import { useWorkTabs } from "./use-work-tabs";

type TProfileTab = (typeof PROFILE_VIEWER_TAB)[number] & { count?: number | null };

const tab = (key: string, i18n_label: string) => ({ key, route: key, i18n_label, selected: `/${key}/` });

export const PERSONAL_TASKS = tab("personal-tasks", "od-personal:tab");
export const REQUEST_TABS: Record<TWorkTab["key"], TProfileTab> = {
  requests: tab("requests", "od-requests:tab.requests"),
  "to-resolve": tab("to-resolve", "od-requests:tab.to_resolve"),
  approvals: tab("approvals", "od-requests:tab.approvals"),
};

/** The tabs of "Your work". Tabs that belong to one person are there only on that person's own page. */
export function useProfileTabs(userId: string | undefined, isAuthorized: boolean): TProfileTab[] {
  const { data: currentUser } = useUser();
  const { tabs } = useWorkTabs();
  const ownTabs =
    currentUser?.id === userId
      ? [PERSONAL_TASKS, ...tabs.map(({ key, count }) => Object.assign({ count }, REQUEST_TABS[key]))]
      : [];
  return [...PROFILE_VIEWER_TAB, ...ownTabs, ...(isAuthorized ? PROFILE_ADMINS_TAB : [])];
}
