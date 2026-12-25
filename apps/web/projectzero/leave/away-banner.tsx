// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Row } from "@plane/blocks/layout";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { leaveService } from "./leave.service";
import { useLeaveSentence } from "./preferences";
import { useLeave, useReloadLeave } from "./use-leave";

/** While the person is away: who decides meanwhile, and the way back. */
export function AwayBanner() {
  const { t } = useTranslation();
  const { data: leave } = useLeave();
  const sentence = useLeaveSentence();
  const reload = useReloadLeave();
  const [isBusy, setIsBusy] = useState(false);
  if (!leave?.now) return null;

  const end = async () => {
    setIsBusy(true);
    try {
      await leaveService.end();
      await reload();
      setToast({ type: "success", title: t("pz-leave:ended") });
    } catch (refusal) {
      setToast({ type: "error", title: (refusal as TPzError).message || t("pz-common:try_again") });
    }
    setIsBusy(false);
  };

  return (
    <Row className="flex shrink-0 flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-subtle bg-layer-1 py-2">
      <p className="min-w-0 flex-1 basis-60 text-body-xs-medium text-primary">{sentence(leave)}</p>
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        label={t("pz-leave:end")}
        loading={isBusy}
        onClick={() => void end()}
      />
    </Row>
  );
}
