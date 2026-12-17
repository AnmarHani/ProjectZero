// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { format } from "date-fns";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { SettingsHeading } from "@/components/settings/heading";
import { emailSettingsService } from "@/orgdesk/services/email-settings.service";
import type { TFailedEmail } from "@/orgdesk/services/email-settings.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";

/** Kinds with a text of their own. */
const KINDS = new Set(["plane", "invitation", "reminder"]);
const ALL = "all";

/** Emails the relay did not take. */
export function FailedEmails() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("od-email-failures", emailSettingsService.failures, {
    // One that is tried again leaves the list and comes back if it fails again.
    refreshInterval: 30_000,
  });
  const [busy, setBusy] = useState("");

  const retry = async (id: string) => {
    setBusy(id);
    try {
      await (id === ALL ? emailSettingsService.retryAll() : emailSettingsService.retry(id));
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-email:failed.not_retried"),
        message: message || t("od-settings:try_again"),
      });
    }
    await mutate();
    setBusy("");
  };

  const when = (time: string) => format(new Date(time), "PP p");
  const columns: DataTableColumn<TFailedEmail>[] = [
    {
      key: "to",
      content: t("od-email:failed.to"),
      tdRender: ({ recipient, kind }) => (
        <div className="flex flex-col py-2">
          <bdi className="break-all">{recipient || t("od-email:failed.nobody")}</bdi>
          <span className="text-caption-md-regular text-tertiary">
            {t(`od-email:kind.${KINDS.has(kind) ? kind : "notice"}`)}
          </span>
        </div>
      ),
    },
    {
      key: "reason",
      content: t("od-email:failed.reason"),
      tdRender: ({ reason, attempts, created_at, next_attempt_at }) => (
        <div className="flex flex-col gap-1 py-2">
          <span>{reason}</span>
          <span className="text-caption-md-regular text-tertiary">
            {t("od-email:failed.tried", { count: attempts, time: when(created_at) })}{" "}
            {next_attempt_at
              ? t("od-email:failed.next", { time: when(next_attempt_at) })
              : t("od-email:failed.given_up")}
          </span>
        </div>
      ),
    },
    {
      key: "retry",
      content: "",
      tdRender: ({ id }) => (
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("od-email:failed.retry")}
          loading={busy === id}
          disabled={!!busy}
          onClick={() => void retry(id)}
        />
      ),
    },
  ];

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("od-email:failed.title")}
        description={
          error
            ? t("od-email:failed.could_not_load")
            : data?.total === 0
              ? t("od-email:failed.none")
              : data && data.total > data.results.length
                ? t("od-email:failed.newest", { shown: data.results.length, total: data.total })
                : undefined
        }
        control={
          data && data.total > 1 ? (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("od-email:failed.retry_all")}
              loading={busy === ALL}
              disabled={!!busy}
              onClick={() => void retry(ALL)}
            />
          ) : undefined
        }
      />
      {!!data?.total && <DataTable columns={columns} data={data.results} keyExtractor={({ id }) => id} />}
    </section>
  );
}
