// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import AnalyticsSectionWrapper from "@/components/analytics/analytics-section-wrapper";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { EmergencyDialog } from "@/orgdesk/emergency/emergency-dialog";
import { overviewService } from "@/orgdesk/services/overview.service";
import type { TProjectCounts } from "@/orgdesk/services/overview.service";
import { useAccess } from "@/orgdesk/store/use-access";
import { OpenItemForm } from "./open-item-form";

/** How much there is in the whole organization, for those who keep it running and cannot open the items. */
export function OrgdeskOrgOverview() {
  const { t, currentLocale } = useTranslation();
  const { me, can } = useAccess();
  const isShown = can("org.overview.read");
  const { data, error, mutate } = useSWR(me && isShown ? ["od-overview", me.id] : null, overviewService.projects);
  if (!isShown) return null;

  const columns: DataTableColumn<TProjectCounts>[] = [
    {
      key: "name",
      content: t("od-overview:project"),
      tdRender: ({ name }) => <bdi className="text-primary">{name}</bdi>,
    },
    {
      key: "managers",
      content: t("od-overview:managers"),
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
      content: t("od-overview:tasks"),
      tdRender: ({ task_count }) => task_count,
    },
  ];

  const body = () => {
    if (!data && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("od-overview:could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (data?.length === 0)
      return (
        <EmptyStateCompact
          assetKey="project"
          title={t("od-overview:empty")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return <DataTable columns={columns} data={data ?? []} keyExtractor={({ id }) => id} isLoading={!data} />;
  };

  return (
    <AnalyticsSectionWrapper
      title={t("od-overview:title")}
      actions={<p className="text-body-xs-regular text-tertiary">{t("od-overview:numbers_only")}</p>}
      headerClassName="flex-wrap"
    >
      <div className="flex flex-col gap-6">
        {body()}
        {can("org.emergency.use") && <OpenItemForm />}
      </div>
      <EmergencyDialog />
    </AnalyticsSectionWrapper>
  );
}
