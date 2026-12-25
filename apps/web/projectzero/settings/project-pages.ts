// SPDX-License-Identifier: AGPL-3.0-only

import { EUserPermissionsLevel } from "@plane/constants";
import type { TProjectSettingsItem, TProjectSettingsTabs } from "@plane/types";
import { useUserPermissions } from "@/hooks/store/user";
import { useAccess } from "@/projectzero/store/use-access";

/** Our pages of the project settings, with the permission that opens each. */
const OURS: Partial<Record<TProjectSettingsTabs, string>> = {
  custom_fields: "project.fields.manage",
  work_item_types: "project.manage",
};

/** Who sees which page of the project settings: Plane's levels open its own pages, our permissions open ours. */
export const useProjectSettingsPages = (workspaceSlug: string | undefined, projectId: string | undefined) => {
  const { allowPermissions } = useUserPermissions();
  const { can } = useAccess();
  return ({ key, access }: TProjectSettingsItem): boolean => {
    if (!workspaceSlug || !projectId) return false;
    const permission = OURS[key];
    return permission
      ? can(permission, { project: projectId })
      : allowPermissions(access, EUserPermissionsLevel.PROJECT, workspaceSlug, projectId);
  };
};
