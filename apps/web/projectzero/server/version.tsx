// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { Badge } from "@makeplane/propel/components/badge";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo, useBrand } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { serverService } from "@/projectzero/services/server.service";
import type { TReleases, TServer, TUpdate } from "@/projectzero/services/server.service";
import { Command } from "./command";

const BADGES = { newer: "brand", current: "success", unchecked: "neutral", unknown: "neutral" } as const;

type Props = { server: TServer; onChecked: (found: TReleases) => unknown; onStarted: (update: TUpdate) => void };

/** The version that runs, whether there is a newer one, and the way to it. */
export function Version({ server, onChecked, onStarted }: Props) {
  const { t } = useTranslation();
  const { product_name } = useBrand();
  const { version, state, latest, check, updater } = server;
  const [isChecking, setIsChecking] = useState(false);
  const [isAsking, setIsAsking] = useState(false);
  const [isStarting, setIsStarting] = useState(false);

  const fail = (refusal: unknown, title: string) =>
    setToast({ type: "error", title, message: (refusal as TPzError).message || t("pz-settings:try_again") });

  const checkNow = async () => {
    setIsChecking(true);
    try {
      await onChecked(await serverService.checkNow());
    } catch (refusal) {
      fail(refusal, t("pz-server:version.not_checked"));
    }
    setIsChecking(false);
  };

  const start = async (next: string) => {
    setIsStarting(true);
    try {
      const { update } = await serverService.startUpdate(next);
      if (update) onStarted(update);
    } catch (refusal) {
      fail(refusal, t("pz-server:version.not_started"));
    }
    setIsStarting(false);
    setIsAsking(false);
  };

  const isNewer = state === "newer" && latest;
  const comesBefore = isNewer && latest.next !== latest.version;

  return (
    <section className="flex flex-col gap-4 rounded-lg border border-subtle bg-layer-2 p-5">
      <div className="flex flex-col items-start gap-4 md:flex-row md:justify-between">
        <div className="flex min-w-0 flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-h5-semibold text-primary">
              {version ? `${product_name} ${version}` : t("pz-server:version.own_build", { product: product_name })}
            </h3>
            <Badge
              variant={BADGES[state]}
              size="sm"
              label={t(`pz-server:version.${state}`, { version: latest?.version ?? "" })}
            />
          </div>
          <p className="text-body-xs-regular text-secondary">
            {state === "unknown"
              ? t("pz-server:version.unknown_about")
              : check.checked_at
                ? t(check.problem ? "pz-server:version.tried" : "pz-server:version.checked", {
                    when: calculateTimeAgo(check.checked_at),
                  })
                : t("pz-server:version.unchecked_about")}
          </p>
        </div>
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t(isChecking ? "pz-server:version.checking" : "pz-server:version.check_now")}
          loading={isChecking}
          onClick={() => void checkNow()}
        />
      </div>

      {check.problem && (
        <Banner
          variant="warning"
          placement="inline"
          title={t("pz-server:version.not_checked")}
          description={check.problem}
        />
      )}

      {isNewer && (
        <div className="flex flex-col items-start gap-3 border-t border-subtle pt-4">
          {comesBefore && (
            <p className="text-body-xs-regular text-secondary">
              {t("pz-server:version.comes_before", { next: latest.next, version: latest.version })}
            </p>
          )}
          {!comesBefore && latest.is_major && (
            <p className="text-body-xs-regular text-secondary">{t("pz-server:version.major")}</p>
          )}
          {updater !== "here" && (
            <div className="flex max-w-full flex-col items-start gap-2">
              <p className="text-body-xs-regular text-secondary">{t(`pz-server:version.updater_${updater}`)}</p>
              <Command text={comesBefore ? `./projectzero update ${latest.next}` : "./projectzero update"} />
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            {updater === "here" && (
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-server:version.update_to", { version: latest.next })}
                onClick={() => setIsAsking(true)}
              />
            )}
            <AnchorButton
              variant="secondary"
              size="md"
              href={latest.notes_url}
              external
              label={t("pz-server:version.notes")}
            />
          </div>
          <ConfirmDialog
            isOpen={isAsking}
            variant="primary"
            title={t("pz-server:confirm.title", { version: latest.next })}
            content={t("pz-server:confirm.about")}
            isSubmitting={isStarting}
            primaryButtonText={{ default: t("pz-server:confirm.start"), loading: t("pz-server:confirm.starting") }}
            handleSubmit={() => start(latest.next)}
            handleClose={() => setIsAsking(false)}
          />
        </div>
      )}
    </section>
  );
}
