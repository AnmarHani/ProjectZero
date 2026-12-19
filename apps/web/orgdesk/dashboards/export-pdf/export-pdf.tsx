// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  Menu,
  MenuContent,
  MenuGroup,
  MenuItem,
  MenuLabel,
  MenuRadioGroup,
  MenuRadioItem,
  MenuSeparator,
  MenuTrigger,
} from "@makeplane/propel/components/menu";
import { DownloadOutline, ExportOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import useLocalStorage from "@/hooks/use-local-storage";
import useSize from "@/hooks/use-window-size";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { DEFAULT_PAGE, ORIENTATIONS, PAGE_SIZES, fileName, knownPage } from "./page";
import type { TOrientation, TPageSize, TPdfPage } from "./page";
import { dashboardPdfService } from "./service";

type Props = {
  dashboardId: string;
  /** The dashboard's name, for the file. */
  name: string;
  /** The filters the screen shows now. Without them the file uses the dashboard's saved filters. */
  filters?: object;
  buttonSize?: "sm" | "md";
};

const save = (file: Blob, name: string) => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
};

/** "Export PDF" in a dashboard's header (design-ui 8.33). The browser remembers the last page size and orientation. */
export function OrgdeskExportPdf({ dashboardId, name, filters, buttonSize = "sm" }: Props) {
  const { t } = useTranslation();
  const { storedValue, setValue } = useLocalStorage<TPdfPage>("od-dashboard-pdf-page", DEFAULT_PAGE);
  const page = knownPage(storedValue);
  const [isPreparing, setIsPreparing] = useState(false);

  const download = async () => {
    setIsPreparing(true);
    try {
      save(await dashboardPdfService.download(dashboardId, page, filters), fileName(name, new Date()));
    } catch (refusal) {
      const { code, message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-dashboard-pdf:not_made"),
        message: code === "pdf_unavailable" || !message ? t("od-dashboard-pdf:try_again") : message,
      });
    }
    setIsPreparing(false);
  };

  const isSm = useSize()[0] >= 640;
  const labelText = t(isPreparing ? "od-dashboard-pdf:preparing" : "od-dashboard-pdf:export");

  return (
    <Menu>
      <MenuTrigger
        render={
          isSm ? (
            <Button
              variant="secondary"
              size={buttonSize}
              stretch="auto"
              icon={<Icon icon={ExportOutline} />}
              label={labelText}
              loading={isPreparing}
            />
          ) : (
            <IconButton
              variant="secondary"
              size={buttonSize}
              aria-label={labelText}
              icon={<Icon icon={ExportOutline} />}
              loading={isPreparing}
            />
          )
        }
      />
      <MenuContent side="bottom" align="end">
        <MenuGroup>
          <MenuLabel>{t("od-dashboard-pdf:size.label")}</MenuLabel>
          <MenuRadioGroup value={page.size} onValueChange={(size: TPageSize) => setValue({ ...page, size })}>
            {PAGE_SIZES.map((size) => (
              <MenuRadioItem key={size} value={size} label={t(`od-dashboard-pdf:size.${size}`)} />
            ))}
          </MenuRadioGroup>
        </MenuGroup>
        <MenuSeparator />
        <MenuGroup>
          <MenuLabel>{t("od-dashboard-pdf:orientation.label")}</MenuLabel>
          <MenuRadioGroup
            value={page.orientation}
            onValueChange={(orientation: TOrientation) => setValue({ ...page, orientation })}
          >
            {ORIENTATIONS.map((orientation) => (
              <MenuRadioItem
                key={orientation}
                value={orientation}
                label={t(`od-dashboard-pdf:orientation.${orientation}`)}
              />
            ))}
          </MenuRadioGroup>
        </MenuGroup>
        <MenuSeparator />
        <MenuItem
          variant="accent"
          icon={<Icon icon={DownloadOutline} />}
          label={t("od-dashboard-pdf:download")}
          onClick={() => void download()}
        />
      </MenuContent>
    </Menu>
  );
}
