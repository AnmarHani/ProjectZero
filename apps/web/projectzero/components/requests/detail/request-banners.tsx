// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useState } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { AccessBanner } from "@/projectzero/emergency/access-banner";
import { requestService } from "@/projectzero/services/request.service";
import type { TRequestDetail } from "../types";
import { useRequest, useRequestCommand } from "./use-request";

type Props = { request: TRequestDetail };

/** What stands above a request, on its page and in the panel. */
export const RequestBanners = ({ request }: Props) => (
  <>
    {request.pz.emergency && <EmergencyBanner number={request.pz.number} access={request.pz.emergency} />}
    {request.pz.deletion && <DeletionBanner request={request} deletion={request.pz.deletion} />}
  </>
);

type TEmergency = NonNullable<TRequestDetail["pz"]["emergency"]>;

/** For as long as emergency access lasts. */
function EmergencyBanner({ number, access }: { number: string; access: TEmergency }) {
  const { t } = useTranslation();
  const { retry } = useRequest(number);
  const { expires_at } = access;
  // The server says then that there is no such request, and the page shows that.
  const end = useCallback(() => {
    setToast({ type: "info", title: t("pz-emergency:banner.ended") });
    void retry();
  }, [retry, t]);
  useEffect(() => {
    const timer = setTimeout(end, new Date(expires_at).getTime() - Date.now());
    return () => clearTimeout(timer);
  }, [expires_at, end]);
  return <AccessBanner {...access} number={number} onEnd={end} />;
}

type TDeletion = NonNullable<TRequestDetail["pz"]["deletion"]>;

/** An org admin asks to delete the request, and a manager of the department answers. Only the managers see this. */
function DeletionBanner({ request: { id, pz }, deletion }: Props & { deletion: TDeletion }) {
  const { t } = useTranslation();
  const command = useRequestCommand();
  const [isAsking, setIsAsking] = useState(false);
  const [busy, setBusy] = useState<"keep" | "agree">();
  const { number } = pz;

  const run = async (answer: "keep" | "agree") => {
    setBusy(answer);
    await command(async () => {
      await (answer === "keep" ? requestService.keep(id) : requestService.deleteForGood(id));
      setToast({ type: "success", title: t(`pz-requests:deletion.done_${answer}`, { number }) });
    });
    setBusy(undefined);
    setIsAsking(false);
  };

  return (
    <>
      <Banner
        variant="warning"
        placement="page"
        title={t("pz-requests:deletion.asked", { name: deletion.by?.display_name ?? "" })}
        description={t("pz-requests:deletion.reason", { reason: deletion.reason })}
        actions={
          <span className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-requests:deletion.keep")}
              loading={busy === "keep"}
              onClick={() => void run("keep")}
            />
            {pz.actions.includes("agree_to_delete") && (
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t("pz-requests:deletion.agree")}
                onClick={() => setIsAsking(true)}
              />
            )}
          </span>
        }
      />
      <ConfirmDialog
        isOpen={isAsking}
        isSubmitting={busy === "agree"}
        title={t("pz-requests:deletion.confirm_title", { number })}
        content={t("pz-requests:deletion.confirm_text")}
        primaryButtonText={{ default: t("pz-requests:deletion.agree"), loading: t("deleting") }}
        secondaryButtonText={t("cancel")}
        handleClose={() => setIsAsking(false)}
        handleSubmit={() => run("agree")}
      />
    </>
  );
}
