// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { dashboardService } from "./dashboard.service";
import type { TDashboard, TDashboardRow } from "./types";

/** The person's own dashboards, then those shared with them. */
export function useDashboards() {
  const { data: user } = useUser();
  return useSWR<TDashboardRow[], TOdError>(user && ["od-dashboards", user.id], () => dashboardService.list(), {
    revalidateOnFocus: false,
  });
}

export function useDashboard(id: string) {
  const { data: user } = useUser();
  return useSWR<TDashboard, TOdError>(user && ["od-dashboard", user.id, id], () => dashboardService.one(id), {
    revalidateOnFocus: false,
    shouldRetryOnError: (error: TOdError) => error.code !== "not_found",
  });
}
