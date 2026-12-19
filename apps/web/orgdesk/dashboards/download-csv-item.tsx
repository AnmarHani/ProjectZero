// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { MenuItem } from "@makeplane/propel/components/menu";
import { DownloadOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { dashboardService } from "./dashboard.service";
import { csvFileName, filenameFromDisposition } from "./export";
import type { TCardMenuProps } from "./extensions";

function saveBlob(file: Blob, name: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
}

/** "Download CSV" in a widget's menu, sending the dashboard's current visit filters. */
export function DownloadCsvMenuItem({ dashboard, card, visitFilters }: TCardMenuProps) {
  const { t } = useTranslation();
  const [isDownloading, setIsDownloading] = useState(false);

  if (card.kind === "text") return null;

  const title = card.title || t(`od-dashboards:card.kind.${card.kind}`);

  const download = async () => {
    setIsDownloading(true);
    try {
      const { blob, disposition } = await dashboardService.cardCsv(dashboard.id, card.id, visitFilters);
      saveBlob(blob, filenameFromDisposition(disposition) ?? csvFileName(title));
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-dashboards:export.csv_failed"),
        message: message || undefined,
      });
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <MenuItem
      icon={<Icon icon={DownloadOutline} />}
      label={t("od-dashboards:card.download_csv")}
      disabled={isDownloading}
      onClick={() => void download()}
    />
  );
}
