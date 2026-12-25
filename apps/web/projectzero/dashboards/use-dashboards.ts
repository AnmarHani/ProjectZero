// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "./dashboard.service";
import { listParams } from "./places";
import type { TDashboardsTab } from "./places";
import type { TDashboard, TDashboardRow } from "./types";

export function useDashboards(scope: TDashboardsTab) {
  const { data: user } = useUser();
  const params = listParams(scope);
  return useSWR<{ results: TDashboardRow[]; can_create?: boolean }, TPzError>(
    user && ["pz-dashboards", user.id, params],
    () => dashboardService.list(params),
    {
      revalidateOnFocus: true,
      shouldRetryOnError: (error: TPzError) => error.code !== "not_found",
    }
  );
}

export function useDashboard(id: string) {
  const { data: user } = useUser();
  return useSWR<TDashboard, TPzError>(user && ["pz-dashboard", user.id, id], () => dashboardService.one(id), {
    revalidateOnFocus: false,
    shouldRetryOnError: (error: TPzError) => error.code !== "not_found",
  });
}
