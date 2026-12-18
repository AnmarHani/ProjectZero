// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { NotFound } from "@/orgdesk/components/not-found";
import { DepartmentSettings } from "@/orgdesk/org/department-settings";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { unitService } from "@/orgdesk/services/unit.service";
import type { TDepartmentSettings } from "@/orgdesk/services/unit.service";
import { OrgdeskSettingsHeader } from "@/orgdesk/settings/page-header";
import type { Route } from "./+types/page";

const CLOSED = new Set(["not_found", "forbidden"]);

/** One department's settings (TK-427). Who does not run it finds no department here, as if there were none. */
export default function DepartmentSettingsPage({ params: { departmentId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR<TDepartmentSettings, TOdError>(
    ["od-department-settings", departmentId],
    () => unitService.department(departmentId),
    { shouldRetryOnError: (refusal: TOdError) => !CLOSED.has(refusal.code) }
  );

  if (error && CLOSED.has(error.code)) return <NotFound />;

  const body = () => {
    if (data) return <DepartmentSettings department={data} onChanged={() => void mutate()} />;
    if (error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("od-units:settings.could_not_load")}
          rootClassName="m-auto"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    return (
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="30px" width="40%" />
        <Loader.Item height="15px" width="20%" />
        <Loader.Item height="36px" width="100%" />
      </Loader>
    );
  };

  return (
    <SettingsContentWrapper header={<OrgdeskSettingsHeader page="departments" current={data?.name.label ?? ""} />}>
      <PageHead title={data?.name.label ?? t("od-units:departments.title")} />
      {body()}
    </SettingsContentWrapper>
  );
}
