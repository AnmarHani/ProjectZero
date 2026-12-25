// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { format } from "date-fns";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { dayAndYear } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestService } from "@/projectzero/services/request.service";

/** A manager asks to delete the closed requests that ended before a day, and another manager or an org admin agrees. */
export function PurgeSection({ department }: { department: string }) {
  const { t } = useTranslation();
  const [before, setBefore] = useState("");
  const [busy, setBusy] = useState<"ask" | "keep" | "agree">();
  const [isConfirming, setIsConfirming] = useState(false);
  const { data, error, mutate } = useSWR(
    ["pz-department-purge", department, before],
    () => requestService.purge(department, before),
    // While the job deletes them, until they are gone.
    { keepPreviousData: true, refreshInterval: (latest) => (latest?.asked?.agreed ? 5000 : 0) }
  );
  if (!data && !error) return null;
  if (data && !data.asked && !data.may.length) return null;
  const { asked, may = [] } = data ?? {};

  const run = async (what: "ask" | "keep" | "agree") => {
    setBusy(what);
    try {
      if (what === "ask") await requestService.askToPurge(department, before);
      if (what === "keep") await requestService.keepClosed(department);
      if (what === "agree") await requestService.agreeToPurge(department);
      setToast({ type: "success", title: t(`pz-requests:purge.done_${what}`) });
      setIsConfirming(false);
    } catch (refusal) {
      setToast({ type: "error", title: (refusal as TPzError).message || t("pz-common:try_again") });
    }
    setBusy(undefined);
    void mutate();
  };

  return (
    <section className="flex flex-col gap-4" aria-label={t("pz-requests:purge.title")}>
      <SettingsHeading variant="h6" title={t("pz-requests:purge.title")} description={t("pz-requests:purge.about")} />
      {error && !data && (
        <Banner
          variant="danger"
          placement="inline"
          title={t("pz-common:try_again")}
          actions={
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void mutate()}
            />
          }
        />
      )}
      {asked?.agreed && (
        <Banner
          variant="info"
          placement="inline"
          title={t("pz-requests:purge.deleting", { day: dayAndYear(asked.before) })}
        />
      )}
      {asked && !asked.agreed && (
        <Banner
          variant="warning"
          placement="inline"
          title={t("pz-requests:purge.asked", {
            name: asked.by.display_name,
            count: asked.count,
            day: dayAndYear(asked.before),
          })}
          description={!may.includes("agree") && t("pz-requests:purge.who_agrees")}
          actions={
            <span className="flex flex-wrap gap-2">
              {may.includes("keep") && (
                <Button
                  variant="secondary"
                  size="sm"
                  stretch="auto"
                  label={t("pz-requests:purge.keep")}
                  loading={busy === "keep"}
                  onClick={() => void run("keep")}
                />
              )}
              {may.includes("agree") && (
                <Button
                  variant="secondary"
                  size="sm"
                  stretch="auto"
                  label={t("pz-requests:purge.agree")}
                  disabled={!asked.count}
                  onClick={() => setIsConfirming(true)}
                />
              )}
            </span>
          }
        />
      )}
      {may.includes("ask") && (
        <div className="flex flex-wrap items-end gap-4">
          <div className="w-56 max-w-full">
            <InputField
              size="lg"
              orientation="vertical"
              type="date"
              label={t("pz-requests:purge.before")}
              max={format(new Date(), "yyyy-MM-dd")}
              value={before}
              onChange={(event) => setBefore(event.target.value)}
            />
          </div>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-requests:purge.ask")}
            loading={busy === "ask"}
            disabled={!before || !data?.count}
            onClick={() => void run("ask")}
          />
          <p role="status" className="basis-full text-body-sm-regular text-secondary">
            {before && data?.count != null
              ? t("pz-requests:purge.count", { count: data.count })
              : t("pz-requests:purge.choose")}
          </p>
        </div>
      )}
      {asked && (
        <ConfirmDialog
          isOpen={isConfirming}
          variant="danger"
          isSubmitting={busy === "agree"}
          title={t("pz-requests:purge.confirm_title", { count: asked.count })}
          content={t("pz-requests:purge.confirm_text")}
          primaryButtonText={{ default: t("pz-requests:purge.agree"), loading: t("deleting") }}
          secondaryButtonText={t("cancel")}
          handleClose={() => setIsConfirming(false)}
          handleSubmit={() => run("agree")}
        />
      )}
    </section>
  );
}
