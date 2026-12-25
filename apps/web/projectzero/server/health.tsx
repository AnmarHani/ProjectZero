// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Badge } from "@makeplane/propel/components/badge";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
import { SettingsControlItem } from "@/components/settings/control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { useAccess } from "@/projectzero/store/use-access";
import { SERVICES } from "@/projectzero/services/server.service";
import type { TServer } from "@/projectzero/services/server.service";

const GIGABYTE = 1024 ** 3;
const inGigabytes = (bytes: number) => (bytes / GIGABYTE).toFixed(1);

/** Below this share of free space, backups and updates may no longer fit. */
const LITTLE = 0.1;

/** Whether the parts of the server answer, and how much room is left. */
export const Health = observer(function Health({ server }: { server: TServer }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { me } = useAccess();
  const { services, memory, disk, backups } = server;
  const { last_backup, last_restore_test, warning } = backups;

  const room = (free: number | null, total: number | null) => {
    if (free === null || !total)
      return <span className="text-body-xs-regular text-secondary">{t("pz-server:health.unknown")}</span>;
    return (
      <div className="flex items-center gap-2">
        {free / total < LITTLE && <Badge variant="warning" size="sm" label={t("pz-server:health.little")} />}
        <span className="text-body-xs-regular text-secondary">
          {t("pz-server:health.free", { free: inGigabytes(free), total: inGigabytes(total) })}
        </span>
      </div>
    );
  };

  const backupText = !last_backup
    ? t("pz-server:health.no_backup")
    : [
        t(last_backup.ok ? "pz-server:health.backup" : "pz-server:health.backup_failed", {
          when: calculateTimeAgo(last_backup.finished_at),
        }),
        last_restore_test &&
          t(last_restore_test.ok ? "pz-server:health.tested" : "pz-server:health.test_failed", {
            when: calculateTimeAgo(last_restore_test.finished_at),
          }),
      ]
        .filter(Boolean)
        .join(" ");

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading variant="h6" title={t("pz-server:health.title")} />
      <div className="flex flex-col">
        {SERVICES.map((name) => (
          <SettingsControlItem
            key={name}
            title={t(`pz-server:health.${name}`)}
            description={t(`pz-server:health.${name}_about`)}
            control={
              <Badge
                variant={services[name] ? "success" : "danger"}
                size="sm"
                label={t(services[name] ? "pz-server:health.answers" : "pz-server:health.silent")}
              />
            }
          />
        ))}
        <SettingsControlItem
          title={t("pz-server:health.memory")}
          description={t("pz-server:health.memory_about")}
          control={room(memory.available, memory.total)}
        />
        <SettingsControlItem
          title={t("pz-server:health.disk")}
          description={t("pz-server:health.disk_about")}
          control={room(disk?.free ?? null, disk?.total ?? null)}
        />
        <SettingsControlItem
          title={t("pz-server:health.backups")}
          description={backupText}
          control={
            <div className="flex items-center gap-3">
              {(warning || last_restore_test?.ok === false) && (
                <Badge variant="warning" size="sm" label={t("pz-server:health.look")} />
              )}
              {me?.settings_pages.includes("jobs") && (
                <Link
                  href={`/${workspaceSlug?.toString()}/settings/jobs`}
                  className="text-body-xs-medium text-accent-primary hover:underline"
                >
                  {t("pz-settings:pages.jobs")}
                </Link>
              )}
            </div>
          }
        />
      </div>
    </section>
  );
});
