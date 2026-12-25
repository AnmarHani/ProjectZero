// SPDX-License-Identifier: AGPL-3.0-only

import { useFormContext } from "react-hook-form";
import { Icon } from "@makeplane/propel/components/icon";
import { FolderOutline, HierarchyOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { IProject } from "@plane/types";
import type { TNewPlace } from "@/projectzero/services/place.service";
import { nodeOf } from "./tree";
import { useTree } from "./use-tree";

/** Plane's window for a new project keeps the place beside its own values, and sends it along. */
export const isList = (values: object) => "kind" in values && values.kind === "list";

/** What the window starts with. A list has the sign of a list until another one is chosen. */
export const startOf = (place: TNewPlace): Partial<IProject> => ({
  ...place,
  ...(isList(place) && { logo_props: { in_use: "icon", icon: { name: "checklist", color: "#6d7b8a" } } }),
});

/** Plane's words for a project, or ours for a list. */
export function useProjectWords(values: object = {}) {
  const { t } = useTranslation();
  const list = isList(values);
  return {
    create: t(list ? "pz-places:list.create" : "create_project"),
    name: t(list ? "pz-places:list.name" : "project_name"),
    id: t(list ? "pz-places:list.id" : "project_id"),
    idAbout: t(list ? "pz-places:list.id_about" : "project_id_tooltip_content"),
  };
}

/** Where the project or list will be, in the window that makes it. */
export function NewProjectPlace() {
  const { t } = useTranslation();
  const { tree } = useTree();
  const { department: departmentId, folder: folderId } = useFormContext().getValues() as Partial<TNewPlace>;
  const department = tree?.departments.find(({ id }) => id === departmentId);
  if (!tree || (!department && !folderId)) return null;
  const folder = folderId ? nodeOf(tree, folderId) : undefined;
  return (
    <p className="flex items-center gap-1.5 text-body-xs-regular text-secondary">
      <span className="sr-only">{t("pz-places:will_be_in")}</span>
      {department && (
        <>
          <Icon icon={HierarchyOutline} tint="tertiary" />
          <bdi>{department.label}</bdi>
        </>
      )}
      {folder && (
        <>
          {department && (
            <span aria-hidden="true" className="text-placeholder">
              /
            </span>
          )}
          <Icon icon={FolderOutline} tint="tertiary" />
          <bdi>{folder.label}</bdi>
        </>
      )}
    </p>
  );
}
