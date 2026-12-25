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
import { emailSettingsService } from "@/projectzero/services/email-settings.service";
import type { TFailedEmail } from "@/projectzero/services/email-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

/** Kinds with a text of their own. */
const KINDS = new Set(["plane", "invitation", "reminder"]);
const ALL = "all";

/** Emails the relay did not take. */
export function FailedEmails() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("pz-email-failures", emailSettingsService.failures, {
    // One that is tried again leaves the list and comes back if it fails again.
    refreshInterval: 30_000,
  });
  const [busy, setBusy] = useState("");

  const retry = async (id: string) => {
    setBusy(id);
    try {
      await (id === ALL ? emailSettingsService.retryAll() : emailSettingsService.retry(id));
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({
        type: "error",
        title: t("pz-email:failed.not_retried"),
        message: message || t("pz-settings:try_again"),
      });
    }
    await mutate();
    setBusy("");
  };

  const when = (time: string) => format(new Date(time), "PP p");
  const columns: DataTableColumn<TFailedEmail>[] = [
    {
      key: "to",
      content: t("pz-email:failed.to"),
      tdRender: ({ recipient, kind }) => (
        <div className="flex flex-col py-2">
          <bdi className="break-all">{recipient || t("pz-email:failed.nobody")}</bdi>
          <span className="text-caption-md-regular text-tertiary">
            {t(`pz-email:kind.${KINDS.has(kind) ? kind : "notice"}`)}
          </span>
        </div>
      ),
    },
    {
      key: "reason",
      content: t("pz-email:failed.reason"),
      tdRender: ({ reason, attempts, created_at, next_attempt_at }) => (
        <div className="flex flex-col gap-1 py-2">
          <span>{reason}</span>
          <span className="text-caption-md-regular text-tertiary">
            {t("pz-email:failed.tried", { count: attempts, time: when(created_at) })}{" "}
            {next_attempt_at
              ? t("pz-email:failed.next", { time: when(next_attempt_at) })
              : t("pz-email:failed.given_up")}
          </span>
        </div>
      ),
    },
    {
      key: "retry",
      content: "",
      // The usual cell cuts what is wider than its share.
      padding: "trigger",
      tdRender: ({ id }) => (
        <div className="w-max px-3 py-2">
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("pz-email:failed.retry")}
            loading={busy === id}
            disabled={!!busy}
            onClick={() => void retry(id)}
          />
        </div>
      ),
    },
  ];

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-email:failed.title")}
        description={
          error
            ? t("pz-email:failed.could_not_load")
            : data?.total === 0
              ? t("pz-email:failed.none")
              : data && data.total > data.results.length
                ? t("pz-email:failed.newest", { shown: data.results.length, total: data.total })
                : undefined
        }
        control={
          data && data.total > 1 ? (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-email:failed.retry_all")}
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
