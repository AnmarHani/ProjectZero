// SPDX-License-Identifier: AGPL-3.0-only

import useSWR, { mutate } from "swr";
import { useUser } from "@/hooks/store/user";
import { refreshClients } from "@/projectzero/clients/use-clients";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { reportsService } from "@/projectzero/services/reports.service";
import type { TProjectReports, TReportWidgets } from "@/projectzero/services/reports.service";
import { useAccess } from "@/projectzero/store/use-access";

const WAITING = 3000;

/** The reports of a project. While one is being made, the list asks again every few seconds. */
export function useProjectReports(projectId: string) {
  const { data: user } = useUser();
  return useSWR<TProjectReports, TPzError>(
    user ? ["pz-reports", user.id, projectId] : null,
    () => reportsService.ofProject(projectId),
    {
      shouldRetryOnError: false,
      refreshInterval: (data) => (data?.results.some(({ state }) => state === "waiting") ? WAITING : 0),
    }
  );
}

/** Every list of reports loads again: of projects and of clients. */
export const refreshReports = () =>
  Promise.all([mutate((key) => Array.isArray(key) && key[0] === "pz-reports"), refreshClients()]);

/** The widgets of the dashboards that the person may open, to choose from. */
export function useReportWidgets(projectId: string, isNeeded: boolean) {
  const { data: user } = useUser();
  return useSWR<TReportWidgets, TPzError>(
    user && isNeeded ? ["pz-report-widgets", user.id, projectId] : null,
    () => reportsService.widgets(projectId),
    { shouldRetryOnError: false, revalidateOnFocus: false }
  );
}

/** Whoever may make a report has the tab, and whoever may open the project once it has one. */
export function useHasReports(projectId: string) {
  const { me, can } = useAccess();
  return can("project.reports.create", { project: projectId }) || !!me?.reports?.includes(projectId);
}
