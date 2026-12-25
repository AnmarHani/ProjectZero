// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { MenuItem } from "@makeplane/propel/components/menu";
import { TemplatesOutline } from "@makeplane/propel/icons";
import type { TContextMenuItem } from "@plane/blocks/context-menu";
import { useTranslation } from "@plane/i18n";
import { useProject } from "@/hooks/store/use-project";
import { useAccess } from "@/projectzero/store/use-access";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import type { TSaveSource } from "./save-as.store";

import { saveAsTemplateItem } from "./save-as/menu-item";

/** "Save as template" for the arrays of menu items that Plane's menus are built from. */
export function useSaveAsTemplateItem(source: TSaveSource | undefined): TContextMenuItem {
  const { t } = useTranslation();
  const { saveAsTemplate } = useProjectZero();
  const { can } = useAccess();
  return (
    saveAsTemplateItem(source, { can, title: t("pz-templates:save.menu"), open: saveAsTemplate.open }) ?? {
      key: "pz-save-as-template",
      action: () => {},
      shouldRender: false,
    }
  );
}

/** The same for a project or list in the sidebar, whose menu takes elements. */
export const SaveProjectAsTemplate = observer(function SaveProjectAsTemplate({ projectId }: { projectId: string }) {
  const { getProjectById } = useProject();
  const name = getProjectById(projectId)?.name ?? "";
  const item = useSaveAsTemplateItem({ kind: "project", id: projectId, projectId, title: name });
  if (!item.shouldRender) return null;
  return <MenuItem icon={<Icon icon={TemplatesOutline} />} label={item.title ?? ""} onClick={item.action} />;
});
