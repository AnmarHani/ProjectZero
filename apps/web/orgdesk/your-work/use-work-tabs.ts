// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { requestService } from "@/orgdesk/services/request.service";

/** The tabs about requests that this person has on "Your work", and how much waits for them in all. */
export function useWorkTabs() {
  const { data: currentUser } = useUser();
  const { data, mutate } = useSWR(currentUser ? ["od-request-tabs", currentUser.id] : null, requestService.workTabs);
  return { tabs: data?.tabs ?? [], sidebarCount: data?.sidebar_count ?? 0, refresh: () => mutate() };
}
