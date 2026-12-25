// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { BackupStatus } from "@/projectzero/jobs/backup-status";
import { FailedJobs } from "@/projectzero/jobs/failed-jobs";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";

export default function BackgroundJobsPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="jobs" />}>
      <PageHead title={t(WORKSPACE_SETTINGS.jobs.i18n_label)} />
      <div className="flex flex-col gap-10">
        <BackupStatus />
        <FailedJobs />
      </div>
    </SettingsContentWrapper>
  );
}
