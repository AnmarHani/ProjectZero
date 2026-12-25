// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { SettingsHeading } from "@/components/settings/heading";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { jobsService } from "@/projectzero/services/jobs.service";
import type { TFailedJob } from "@/projectzero/services/jobs.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useAccess } from "@/projectzero/store/use-access";
import { useJobsSummary } from "./failing-banner";

/** What the server tried in the background and gave up. */
export function FailedJobs() {
  const { t } = useTranslation();
  const { me } = useAccess();
  const { mutate: reloadSummary } = useJobsSummary();
  const { data, error, mutate } = useSWR(me && ["pz-failed-jobs", me.id], jobsService.failed, {
    // One that is tried again leaves the list and comes back if it fails again.
    refreshInterval: 30_000,
  });
  const [busy, setBusy] = useState("");

  const retry = async (id: string) => {
    setBusy(id);
    try {
      await jobsService.retry(id);
    } catch (refusal) {
      const { code, message } = refusal as TPzError;
      // Someone else was faster, and the list shows it.
      if (code !== "not_found") {
        setToast({ type: "error", title: t("pz-jobs:not_retried"), message: message || t("pz-common:try_again") });
      }
    }
    await Promise.all([mutate(), reloadSummary()]);
    setBusy("");
  };

  const columns: DataTableColumn<TFailedJob>[] = [
    {
      key: "what",
      content: t("pz-jobs:what"),
      tdRender: ({ kind_label }) => <div className="min-w-32 py-2 whitespace-normal">{kind_label}</div>,
    },
    {
      key: "when",
      content: t("pz-jobs:when"),
      tdRender: ({ failed_at }) => <span className="text-secondary">{dateAndTime(failed_at)}</span>,
    },
    {
      key: "attempts",
      content: t("pz-jobs:attempts"),
      tdRender: ({ attempts }) => <span className="text-secondary">{attempts ?? t("pz-jobs:not_shown")}</span>,
    },
    {
      key: "reason",
      content: t("pz-jobs:reason"),
      tdRender: ({ explanation }) => (
        <div className="min-w-64 py-2 whitespace-normal text-secondary">{explanation ?? t("pz-jobs:private")}</div>
      ),
    },
    ...(data?.results.some(({ can_retry }) => can_retry)
      ? [
          {
            key: "retry",
            content: "",
            tdRender: ({ id, can_retry }: TFailedJob) =>
              can_retry && (
                <Button
                  variant="secondary"
                  size="sm"
                  stretch="auto"
                  label={t("common.retry")}
                  loading={busy === id}
                  disabled={!!busy}
                  onClick={() => void retry(id)}
                />
              ),
          },
        ]
      : []),
  ];

  const body = () => {
    if (!data && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-jobs:could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (data?.total === 0)
      return (
        <EmptyStateCompact
          assetKey="workflow"
          title={t("pz-jobs:none")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return <DataTable columns={columns} data={data?.results ?? []} keyExtractor={({ id }) => id} isLoading={!data} />;
  };

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-jobs:failed")}
        description={
          data && data.total > data.results.length
            ? t("pz-jobs:newest", { shown: data.results.length, total: data.total })
            : t("pz-jobs:failed_about")
        }
      />
      {body()}
    </section>
  );
}
