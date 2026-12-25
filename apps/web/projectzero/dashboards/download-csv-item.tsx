// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { MenuItem } from "@makeplane/propel/components/menu";
import { DownloadOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { saveFile } from "@/projectzero/save-file";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "./dashboard.service";
import { csvFileName, filenameFromDisposition } from "./export";
import type { TCardMenuProps } from "./extensions";
import { useQuick } from "./quick-context";

/** "Download CSV" in a widget's menu, sending the dashboard's current visit filters. */
export function DownloadCsvMenuItem({ dashboard, card, visitFilters, month }: TCardMenuProps) {
  const { t } = useTranslation();
  const quick = useQuick();
  const [isDownloading, setIsDownloading] = useState(false);

  if (card.kind === "text") return null;

  const title = card.title || t(`pz-dashboards:card.kind.${card.kind}`);

  const download = async () => {
    setIsDownloading(true);
    try {
      const { blob, disposition } = await dashboardService.cardCsv(dashboard.id, card.id, visitFilters, month, quick);
      saveFile(blob, filenameFromDisposition(disposition) ?? csvFileName(title));
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({
        type: "error",
        title: t("pz-dashboards:export.csv_failed"),
        message: message || undefined,
      });
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <MenuItem
      icon={<Icon icon={DownloadOutline} />}
      label={t("pz-dashboards:card.download_csv")}
      disabled={isDownloading}
      onClick={() => void download()}
    />
  );
}
