// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import useSWR from "swr";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import AnalyticsWrapper from "@/components/analytics/analytics-wrapper";
import AnalyticsSectionWrapper from "@/components/analytics/analytics-section-wrapper";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { overviewService } from "@/projectzero/services/overview.service";
import type { TProjectCounts } from "@/projectzero/services/overview.service";
import { useAccess } from "@/projectzero/store/use-access";
import { RequestCountsByDepartment, RequestCountsByType, useReadRequests } from "./request-counts";

/** The requests of the departments whose requests the person reads. Then how much there is in the whole organization,
 * for those who keep it running and cannot open the items. */
export function ProjectZeroOrgOverview({ tab = "overview", children }: { tab?: string; children?: ReactNode }) {
  const { t, currentLocale } = useTranslation();
  const { me, can } = useAccess();
  const counts = tab === "overview" && can("org.overview.read");
  const { data, error, mutate } = useSWR(me && counts ? ["pz-overview", me.id] : null, overviewService.counts);
  const read = useReadRequests(tab === "overview");
  if (!counts && !read?.length) return children ?? null;

  const columns: DataTableColumn<TProjectCounts>[] = [
    {
      key: "name",
      content: t("pz-overview:project"),
      tdRender: ({ name }) => <bdi className="text-primary">{name}</bdi>,
    },
    {
      key: "managers",
      content: t("pz-overview:managers"),
      tdRender: ({ managers }) => (
        <div className="min-w-40 py-2 whitespace-normal">
          {managers.length > 0 ? (
            new Intl.ListFormat(currentLocale).format(managers.map(({ display_name }) => display_name))
          ) : (
            <span className="text-tertiary">{t("common.none")}</span>
          )}
        </div>
      ),
    },
    {
      key: "tasks",
      content: t("pz-overview:tasks"),
      tdRender: ({ task_count }) => task_count,
    },
  ];

  const body = () => {
    if (!data && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-overview:could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (data?.projects.length === 0)
      return (
        <EmptyStateCompact
          assetKey="project"
          title={t("pz-overview:empty")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return <DataTable columns={columns} data={data?.projects ?? []} keyExtractor={({ id }) => id} isLoading={!data} />;
  };

  const overview = (
    <div className="flex flex-col gap-10">
      {!!read?.length && <RequestCountsByDepartment rows={read} />}
      {counts && (
        <AnalyticsSectionWrapper
          title={t("pz-overview:title")}
          actions={<p className="text-body-xs-regular text-tertiary">{t("pz-overview:numbers_only")}</p>}
          headerClassName="flex-wrap text-wrap"
        >
          <div className="flex flex-col gap-6">
            {(data || !error) && <RequestCountsByType rows={data?.requests} />}
            {body()}
          </div>
        </AnalyticsSectionWrapper>
      )}
    </div>
  );

  // With no projects Plane skips the tabs. Keep its native empty state below the organization counts.
  if (!children) return overview;
  return (
    <div className="size-full overflow-y-auto">
      <AnalyticsWrapper i18nTitle="common.overview">{overview}</AnalyticsWrapper>
      <div className="px-page-x py-8">{children}</div>
    </div>
  );
}
