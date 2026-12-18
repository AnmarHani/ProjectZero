// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { MenuItem } from "@makeplane/propel/components/menu";
import { TemplatesOutline } from "@makeplane/propel/icons";
import type { TContextMenuItem } from "@plane/blocks/context-menu";
import { useTranslation } from "@plane/i18n";
import { useProject } from "@/hooks/store/use-project";
import { useAccess } from "@/orgdesk/store/use-access";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import type { TSaveSource } from "./save-as.store";

/** Saving needs the right to change the thing: adding work items for a work item or a cycle, managing a project (FR-24.41). */
const NEEDS = { work_item: "project.items.write", cycle: "project.items.write", project: "project.manage" } as const;

/** "Save as template" for the arrays of menu items that Plane's menus are built from. */
export function useSaveAsTemplateItem(source: TSaveSource | undefined): TContextMenuItem {
  const { t } = useTranslation();
  const { saveAsTemplate } = useOrgdesk();
  const { can } = useAccess();
  return {
    key: "od-save-as-template",
    title: t("od-templates:save.menu"),
    icon: TemplatesOutline,
    action: () => source && saveAsTemplate.open(source),
    shouldRender: !!source && can(NEEDS[source.kind], { project: source.projectId }),
  };
}

/** The same for a project or list in the sidebar, whose menu takes elements. */
export const SaveProjectAsTemplate = observer(function SaveProjectAsTemplate({ projectId }: { projectId: string }) {
  const { getProjectById } = useProject();
  const name = getProjectById(projectId)?.name ?? "";
  const item = useSaveAsTemplateItem({ kind: "project", id: projectId, projectId, title: name });
  if (!item.shouldRender) return null;
  return <MenuItem icon={<Icon icon={TemplatesOutline} />} label={item.title ?? ""} onClick={item.action} />;
});
