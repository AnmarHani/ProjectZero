// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { jobsService } from "@/projectzero/services/jobs.service";
import { useAccess } from "@/projectzero/store/use-access";

export const useJobsSummary = () => {
  const { me } = useAccess();
  const mayRead = me?.settings_pages.includes("jobs");
  return useSWR(mayRead ? ["pz-jobs-summary", me?.id] : null, jobsService.summary, { refreshInterval: 60_000 });
};

/** On every page of the workspace settings while a background job fails again and again, or while none is done. */
export function FailingJobsBanner() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const pathname = usePathname();
  const { data } = useJobsSummary();
  if (!data?.failing_repeatedly && !data?.waiting_since) return null;

  const description = () => {
    if (data.waiting_since) return t("pz-jobs:banner.stopped", { time: dateAndTime(data.waiting_since) });
    if (data.oldest_failed_at)
      return t("pz-jobs:banner.failed", { count: data.failed, time: dateAndTime(data.oldest_failed_at) });
    return t("pz-jobs:banner.tried_again");
  };

  const { href } = WORKSPACE_SETTINGS.jobs;
  return (
    <Banner
      variant="warning"
      placement="page"
      title={t(data.waiting_since ? "pz-jobs:banner.stopped_title" : "pz-jobs:banner.title")}
      description={description()}
      actions={
        !pathname.includes(href) && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("pz-jobs:banner.open")}
            nativeButton={false}
            render={<Link href={`/${workspaceSlug}${href}`} />}
          />
        )
      }
    />
  );
}
