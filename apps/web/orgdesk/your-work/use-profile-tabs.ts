// SPDX-License-Identifier: AGPL-3.0-only

import { PROFILE_ADMINS_TAB, PROFILE_VIEWER_TAB } from "@plane/constants";
import { useUser } from "@/hooks/store/user";

export const PERSONAL_TASKS = {
  key: "personal-tasks",
  route: "personal-tasks",
  i18n_label: "od-personal:tab",
  selected: "/personal-tasks/",
};

/** The tabs of "Your work". Tabs that belong to one person are there only on that person's own page. */
export function useProfileTabs(userId: string | undefined, isAuthorized: boolean) {
  const { data: currentUser } = useUser();
  const ownTabs = currentUser?.id === userId ? [PERSONAL_TASKS] : [];
  return [...PROFILE_VIEWER_TAB, ...ownTabs, ...(isAuthorized ? PROFILE_ADMINS_TAB : [])];
}
