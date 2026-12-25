// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { emergencyService } from "@/projectzero/services/emergency.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

type Props = { number: string; reason: string; expires_at: string; onEnd: () => void };

/** Stays above the opened item for as long as it can be read. */
export function AccessBanner({ number, reason, expires_at, onEnd }: Props) {
  const { t } = useTranslation();
  const [ending, setEnding] = useState(false);
  const end = async () => {
    setEnding(true);
    try {
      await emergencyService.end(number);
      onEnd();
    } catch (error) {
      const { code, message } = error as TPzError;
      if (code === "not_found" || code === "forbidden") return onEnd();
      setEnding(false);
      setToast({ type: "error", title: t("pz-emergency:banner.retry"), message: message || t("pz-common:try_again") });
    }
  };
  return (
    <Banner
      variant="danger"
      placement="page"
      title={t("pz-emergency:banner.until", { time: dateAndTime(expires_at) })}
      description={t("pz-emergency:banner.reason", { reason })}
      actions={
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          loading={ending}
          label={t("pz-emergency:banner.end")}
          onClick={() => void end()}
        />
      }
    />
  );
}
