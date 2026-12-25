// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Icon } from "@makeplane/propel/components/icon";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { DownloadOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import useLocalStorage from "@/hooks/use-local-storage";
import { label } from "@/projectzero/i18n/label";
import { saveFile } from "@/projectzero/save-file";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useDashboardEditor } from "../editor/context";
import { useQuick } from "../quick-context";
import type { TDashboard } from "../types";
import { mergeFilterTrees } from "../visit-filters";
import { DEFAULT_PAGE, ORIENTATIONS, PAGE_SIZES, fileName, knownPage } from "./page";
import type { TOrientation, TPageSize, TPdfPage } from "./page";
import { dashboardPdfService } from "./service";

/** The dashboard as a file, with what is chosen above it now. The browser remembers the last size and orientation. */
export function ExportPdfDialog({ dashboard, onClose }: { dashboard: TDashboard; onClose: () => void }) {
  const { t, currentLocale } = useTranslation();
  const id = useId();
  const editor = useDashboardEditor();
  const quick = useQuick();
  const { storedValue, setValue } = useLocalStorage<TPdfPage>("pz-dashboard-pdf-page", DEFAULT_PAGE);
  const page = knownPage(storedValue);
  const [isPreparing, setIsPreparing] = useState(false);

  const download = async () => {
    setIsPreparing(true);
    try {
      const filters = mergeFilterTrees(dashboard.filters, editor?.visitFilters);
      const file = await dashboardPdfService.download(dashboard.id, page, filters, editor?.months, quick);
      saveFile(file, fileName(label(dashboard.name, currentLocale), new Date()));
      onClose();
    } catch (refusal) {
      const { code, message } = refusal as TPzError;
      setToast({
        type: "error",
        title: t("pz-dashboard-pdf:not_made"),
        message: code === "pdf_unavailable" || !message ? t("pz-dashboard-pdf:try_again") : message,
      });
      setIsPreparing(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-dashboard-pdf:export")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="grid grid-cols-2 gap-4">
              <RadioGroupField
                name={`${id}-size`}
                size="md"
                density="comfortable"
                label={t("pz-dashboard-pdf:size.label")}
                value={page.size}
                onValueChange={(size: TPageSize) => setValue({ ...page, size })}
              >
                {PAGE_SIZES.map((size) => (
                  <RadioGroupFieldOption key={size} value={size} label={t(`pz-dashboard-pdf:size.${size}`)} />
                ))}
              </RadioGroupField>
              <RadioGroupField
                name={`${id}-orientation`}
                size="md"
                density="comfortable"
                label={t("pz-dashboard-pdf:orientation.label")}
                value={page.orientation}
                onValueChange={(orientation: TOrientation) => setValue({ ...page, orientation })}
              >
                {ORIENTATIONS.map((orientation) => (
                  <RadioGroupFieldOption
                    key={orientation}
                    value={orientation}
                    label={t(`pz-dashboard-pdf:orientation.${orientation}`)}
                  />
                ))}
              </RadioGroupField>
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("common.cancel")} onClick={onClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            icon={<Icon icon={DownloadOutline} />}
            label={t(isPreparing ? "pz-dashboard-pdf:preparing" : "pz-dashboard-pdf:download")}
            loading={isPreparing}
            onClick={() => void download()}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
