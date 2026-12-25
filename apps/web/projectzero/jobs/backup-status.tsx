// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { Badge } from "@makeplane/propel/components/badge";
import { Banner } from "@makeplane/propel/components/banner";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo, useBrand } from "@plane/utils";
import { SettingsControlItem } from "@/components/settings/control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { jobsService } from "@/projectzero/services/jobs.service";
import type { TBackups } from "@/projectzero/services/jobs.service";

/** The guide with the commands, in the public repository. */
const GUIDE = "/blob/HEAD/docs/backup-and-restore.md";

const warningsOf = ({ warning, last_backup, last_restore_test }: TBackups) => [
  ...(warning === "stale" && !last_backup ? ["never" as const] : warning ? [warning] : []),
  ...(last_restore_test?.ok === false ? ["test_failed" as const] : []),
];

/** How old the last backup is, whether it can be restored, and what to do when something is wrong. */
export function BackupStatus() {
  const { t } = useTranslation();
  const { source_url } = useBrand();
  const { data, error, mutate } = useSWR("pz-backups", jobsService.backups);

  const age = (run: TBackups["last_backup"], never: string) => (
    <div className="flex items-center gap-2">
      {run && !run.ok && <Badge variant="danger" size="sm" label={t("pz-jobs:backups.failed_badge")} />}
      <span className="text-body-xs-regular text-secondary">{run ? calculateTimeAgo(run.finished_at) : never}</span>
    </div>
  );

  const body = () => {
    if (!data && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-jobs:backups.could_not_load")}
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
    const { last_backup, last_restore_test, target_set, encrypted } = data;
    return (
      <>
        {warningsOf(data).map((warning) => (
          <Banner
            key={warning}
            variant={warning === "no_target" ? "warning" : "danger"}
            placement="inline"
            title={t(`pz-jobs:backups.${warning}.title`)}
            description={t(`pz-jobs:backups.${warning}.do`)}
            actions={
              source_url && (
                <AnchorButton
                  variant="secondary"
                  size="sm"
                  href={source_url.replace(/\/+$/, "") + GUIDE}
                  external
                  label={t("pz-jobs:backups.guide")}
                />
              )
            }
          />
        ))}
        <div className="flex flex-col">
          <SettingsControlItem
            title={t("pz-jobs:backups.last")}
            description={last_backup ? dateAndTime(last_backup.finished_at) : t("pz-jobs:backups.last_about")}
            control={age(last_backup, t("pz-jobs:backups.none"))}
          />
          <SettingsControlItem
            title={t("pz-jobs:backups.test")}
            description={
              last_restore_test ? dateAndTime(last_restore_test.finished_at) : t("pz-jobs:backups.test_about")
            }
            control={age(last_restore_test, t("pz-jobs:backups.not_tested"))}
          />
          <SettingsControlItem
            title={t("pz-jobs:backups.copy")}
            description={t(target_set && !encrypted ? "pz-jobs:backups.copy_open" : "pz-jobs:backups.copy_about")}
            control={
              <span className="text-body-xs-regular text-secondary">
                {t(target_set ? "pz-jobs:backups.copy_set" : "pz-jobs:backups.copy_not_set")}
              </span>
            }
          />
        </div>
      </>
    );
  };

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading variant="h6" title={t("pz-jobs:backups.title")} description={t("pz-jobs:backups.about")} />
      {body()}
    </section>
  );
}
