// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { ExportOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { FORMATS } from "@/projectzero/exports/query";
import { saveFile } from "@/projectzero/save-file";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { projectsOverviewService } from "@/projectzero/services/projects-overview.service";
import type { TOverviewFormat } from "@/projectzero/services/projects-overview.service";

/** The projects of the page, in its order, as a table for Excel. */
export function ExportButton({ projects }: { projects: string[] }) {
  const { t } = useTranslation();
  const [isPreparing, setIsPreparing] = useState(false);

  const download = async (format: TOverviewFormat) => {
    setIsPreparing(true);
    try {
      const file = await projectsOverviewService.export(projects, format);
      saveFile(file, `${t("pz-projects-overview:file_name")}.${format}`);
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-exports:not_made"), message: message || t("pz-exports:try_again") });
    }
    setIsPreparing(false);
  };

  return (
    <Menu>
      <MenuTrigger
        render={
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            icon={<Icon icon={ExportOutline} />}
            label={t("pz-exports:export")}
            loading={isPreparing}
            disabled={projects.length === 0}
          />
        }
      />
      <MenuContent side="bottom" align="end">
        {FORMATS.map((format) => (
          <MenuItem key={format} label={t(`pz-exports:format.${format}`)} onClick={() => void download(format)} />
        ))}
      </MenuContent>
    </Menu>
  );
}
