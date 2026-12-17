// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { BackupStatus } from "@/orgdesk/jobs/backup-status";
import { FailedJobs } from "@/orgdesk/jobs/failed-jobs";
import { OrgdeskSettingsHeader } from "@/orgdesk/settings/page-header";

export default function BackgroundJobsPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<OrgdeskSettingsHeader page="jobs" />}>
      <PageHead title={t(WORKSPACE_SETTINGS.jobs.i18n_label)} />
      <div className="flex flex-col gap-10">
        <BackupStatus />
        <FailedJobs />
      </div>
    </SettingsContentWrapper>
  );
}
