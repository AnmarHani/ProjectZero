// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { dateAndTime } from "@/orgdesk/i18n/dates";
import { jobsService } from "@/orgdesk/services/jobs.service";
import { useAccess } from "@/orgdesk/store/use-access";

export const useJobsSummary = () => {
  const { me } = useAccess();
  const mayRead = me?.settings_pages.includes("jobs");
  return useSWR(mayRead ? ["od-jobs-summary", me?.id] : null, jobsService.summary, { refreshInterval: 60_000 });
};

/** On every page of the workspace settings while a background job fails again and again. */
export function FailingJobsBanner() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const pathname = usePathname();
  const { data } = useJobsSummary();
  if (!data?.failing_repeatedly) return null;

  const { href } = WORKSPACE_SETTINGS.jobs;
  return (
    <Banner
      variant="warning"
      placement="page"
      title={t("od-jobs:banner.title")}
      description={
        data.oldest_failed_at
          ? t("od-jobs:banner.failed", { count: data.failed, time: dateAndTime(data.oldest_failed_at) })
          : t("od-jobs:banner.tried_again")
      }
      actions={
        !pathname.includes(href) && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("od-jobs:banner.open")}
            nativeButton={false}
            render={<Link href={`/${workspaceSlug}${href}`} />}
          />
        )
      }
    />
  );
}
