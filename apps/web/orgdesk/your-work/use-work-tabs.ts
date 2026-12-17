// SPDX-License-Identifier: AGPL-3.0-only

import { sumBy } from "lodash-es";
import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { requestService } from "@/orgdesk/services/request.service";

/** The tabs about requests that this person has on "Your work", and how much waits for them in all. */
export function useWorkTabs() {
  const { data: currentUser } = useUser();
  const { data, error, mutate } = useSWR(
    currentUser ? ["od-request-tabs", currentUser.id] : null,
    requestService.workTabs
  );
  const sidebarCount = data?.sidebar_count ?? 0;
  // The server counts the person's own requests that need their answer in the sum only. Their tab shows them too, or
  // the number in the sidebar would lead nowhere.
  const others = sumBy(data?.tabs, ({ count }) => count ?? 0);
  const tabs = data?.tabs.map(({ key, count }) => ({ key, count: key === "requests" ? sidebarCount - others : count }));
  return { tabs: tabs ?? [], isLoading: !data && !error, sidebarCount, refresh: () => mutate() };
}
