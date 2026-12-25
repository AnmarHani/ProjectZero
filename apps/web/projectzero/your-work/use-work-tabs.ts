// SPDX-License-Identifier: AGPL-3.0-only

import { sumBy } from "lodash-es";
import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { requestService } from "@/projectzero/services/request.service";

/** The tabs about requests that this person has on "Your work", and how much waits for them in all. */
export function useWorkTabs() {
  const { data: currentUser } = useUser();
  const { data, error, mutate } = useSWR(
    currentUser ? ["pz-request-tabs", currentUser.id] : null,
    requestService.workTabs
  );
  const sidebarCount = data?.sidebar_count ?? 0;
  // The server counts the person's own requests that need their answer in the sum only. Their tab shows them too, or
  // the number in the sidebar would lead nowhere.
  const requests = data?.tabs.filter(({ key }) => ["requests", "to-resolve", "approvals"].includes(key));
  const others = sumBy(requests, ({ count }) => count ?? 0);
  const tabs = requests?.map(({ key, count }) => ({ key, count: key === "requests" ? sidebarCount - others : count }));
  return {
    myTeams: data?.tabs.find(({ key }) => key === "my_teams"),
    error,
    tabs: tabs ?? [],
    isLoading: !data && !error,
    sidebarCount,
    refresh: mutate,
  };
}
