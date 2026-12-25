// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { PROFILE_ADMINS_TAB, PROFILE_VIEWER_TAB } from "@plane/constants";
import { useUser } from "@/hooks/store/user";
import { useQuestions } from "@/projectzero/automations/questions/question";
import type { TWorkTab } from "@/projectzero/components/requests/types";
import { TIME_KEYS, timeService } from "@/projectzero/services/time.service";
import { useAccess } from "@/projectzero/store/use-access";
import { othersTabs } from "./others-tabs";
import { useWorkTabs } from "./use-work-tabs";

type TProfileTab = (typeof PROFILE_VIEWER_TAB)[number] & {
  count?: number | null;
  /** It is in the menu "More", and stands in the row only while it is open. */
  isInMore?: boolean;
};

const tab = (key: string, i18n_label: string) => ({ key, route: key, i18n_label, selected: `/${key}/` });

export const OVERVIEW: TProfileTab = { ...PROFILE_VIEWER_TAB[0], i18n_label: "pz-your-work:tab.overview" };
export const PERSONAL_TASKS = tab("personal-tasks", "pz-personal:private_tab");
export const REQUEST_TABS: Record<TWorkTab["key"], TProfileTab> = {
  my_teams: tab("my-teams", "pz-team-work:tab"),
  requests: tab("requests", "pz-requests:tab.requests"),
  "to-resolve": tab("to-resolve", "pz-requests:tab.to_resolve"),
  approvals: tab("approvals", "pz-requests:tab.approvals"),
};
export const DRAFTS = tab("drafts", "pz-your-work:tab.drafts");
export const TIME = tab("time", "pz-time:tab");
const ASSIGNED = tab("assigned", "pz-your-work:tab.assigned");
const OTHERS = PROFILE_ADMINS_TAB.filter(({ key }) => key !== ASSIGNED.key);

/** The tabs of "Your work". */
export function useProfileTabs(userId: string | undefined, isAuthorized: boolean): TProfileTab[] {
  const { data: currentUser } = useUser();
  const { can } = useAccess();
  const { tabs: ofRequests, myTeams } = useWorkTabs();
  // Automations ask for approvals too, also people who never decide about a request.
  const { data: questions } = useQuestions();
  const asked = questions?.length ?? 0;
  const hasApprovals = ofRequests.some(({ key }) => key === "approvals");
  const tabs = [...ofRequests, ...(asked && !hasApprovals ? [{ key: "approvals" as const, count: 0 }] : [])].map(
    ({ key, count }) => ({ key, count: key === "approvals" ? (count ?? 0) + asked : count })
  );
  // The top bar asks for the same, so this is no extra call. Only one who logs time, or has, sees the tab.
  const { data: timer } = useSWR(currentUser ? TIME_KEYS.timer(currentUser.id) : null, () => timeService.timer(), {
    shouldRetryOnError: false,
  });
  if (currentUser?.id !== userId) return othersTabs(isAuthorized, can("org.access.manage"));
  return [
    OVERVIEW,
    ...(isAuthorized ? [ASSIGNED] : []),
    ...(myTeams ? [{ ...REQUEST_TABS.my_teams, count: myTeams.count }] : []),
    PERSONAL_TASKS,
    ...tabs.map(({ key, count }) => Object.assign({ count }, REQUEST_TABS[key])),
    DRAFTS,
    ...(timer?.can_log ? [TIME] : []),
    ...(isAuthorized ? OTHERS.map((other) => Object.assign({ isInMore: true }, other)) : []),
  ];
}
