// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { Badge } from "@makeplane/propel/components/badge";
import { Banner } from "@makeplane/propel/components/banner";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
import { SettingsControlItem } from "@/components/settings/control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { dateAndTime } from "@/orgdesk/i18n/dates";
import { jobsService } from "@/orgdesk/services/jobs.service";
import type { TBackups } from "@/orgdesk/services/jobs.service";

/** For whoever runs the server. In the repository, where the commands are run. */
const RUNBOOK = "docs/runbook-backup.md";

const warningsOf = ({ warning, last_backup, last_restore_test }: TBackups) => [
  ...(warning === "stale" && !last_backup ? ["never" as const] : warning ? [warning] : []),
  ...(last_restore_test?.ok === false ? ["test_failed" as const] : []),
];

/** How old the last backup is, whether it can be restored, and what to do when something is wrong. */
export function BackupStatus() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("od-backups", jobsService.backups);

  /** The path stays in one piece, also within Arabic text. */
  const whatToDo = (warning: string) => {
    const [before, after] = t(`od-jobs:backups.${warning}.do`, { file: RUNBOOK }).split(RUNBOOK);
    return (
      <>
        {before}
        <bdi className="whitespace-nowrap">{RUNBOOK}</bdi>
        {after}
      </>
    );
  };
  const age = (run: TBackups["last_backup"], never: string) => (
    <div className="flex items-center gap-2">
      {run && !run.ok && <Badge variant="danger" size="sm" label={t("od-jobs:backups.failed_badge")} />}
      <span className="text-body-xs-regular text-secondary">{run ? calculateTimeAgo(run.finished_at) : never}</span>
    </div>
  );

  const body = () => {
    if (!data && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("od-jobs:backups.could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (!data)
      return (
        <Loader className="flex flex-col gap-4">
          <Loader.Item height="48px" width="100%" />
          <Loader.Item height="48px" width="100%" />
          <Loader.Item height="48px" width="100%" />
        </Loader>
      );
    const { last_backup, last_restore_test, target_set } = data;
    return (
      <>
        {warningsOf(data).map((warning) => (
          <Banner
            key={warning}
            variant={warning === "no_target" ? "warning" : "danger"}
            placement="inline"
            title={t(`od-jobs:backups.${warning}.title`)}
            description={whatToDo(warning)}
          />
        ))}
        <div className="flex flex-col">
          <SettingsControlItem
            title={t("od-jobs:backups.last")}
            description={last_backup ? dateAndTime(last_backup.finished_at) : t("od-jobs:backups.last_about")}
            control={age(last_backup, t("od-jobs:backups.none"))}
          />
          <SettingsControlItem
            title={t("od-jobs:backups.test")}
            description={
              last_restore_test ? dateAndTime(last_restore_test.finished_at) : t("od-jobs:backups.test_about")
            }
            control={age(last_restore_test, t("od-jobs:backups.not_tested"))}
          />
          <SettingsControlItem
            title={t("od-jobs:backups.copy")}
            description={t("od-jobs:backups.copy_about")}
            control={
              <span className="text-body-xs-regular text-secondary">
                {t(target_set ? "od-jobs:backups.copy_set" : "od-jobs:backups.copy_not_set")}
              </span>
            }
          />
        </div>
      </>
    );
  };

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading variant="h6" title={t("od-jobs:backups.title")} description={t("od-jobs:backups.about")} />
      {body()}
    </section>
  );
}
