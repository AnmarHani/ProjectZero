// SPDX-License-Identifier: AGPL-3.0-only

import {
  AccessAndRolesOutline,
  AiStarOneOutline,
  AuditLogsOutline,
  AutomationsOutline,
  CalendarOutline,
  HierarchyOutline,
  LogInOutline,
  MailOutline,
} from "@makeplane/propel/icons";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import { EUserPermissionsLevel } from "@plane/constants";
import type { TOrgdeskSettingsPage, TWorkspaceSettingsItem, TWorkspaceSettingsTabs } from "@plane/types";
import { useUserPermissions } from "@/hooks/store/user";
import { useAccess } from "@/orgdesk/store/use-access";

export const ORGDESK_SETTINGS_ICONS: Record<TOrgdeskSettingsPage, IconGlyph> = {
  departments: HierarchyOutline,
  roles: AccessAndRolesOutline,
  "sign-in": LogInOutline,
  email: MailOutline,
  ai: AiStarOneOutline,
  meetings: CalendarOutline,
  "audit-log": AuditLogsOutline,
  jobs: AutomationsOutline,
};

/** A page joins this list together with its route, so that nobody opens an empty one. */
const BUILT = new Set<TWorkspaceSettingsTabs>([
  "departments",
  "roles",
  "sign-in",
  "email",
  "ai",
  "meetings",
  "audit-log",
  "jobs",
]);

/** Who sees which page of the workspace settings: Plane's levels open its own pages, our server opens ours. */
export const useSettingsPages = (workspaceSlug: string | undefined) => {
  const { allowPermissions } = useUserPermissions();
  const { me, isLoading } = useAccess();
  const opened: TWorkspaceSettingsTabs[] = me?.settings_pages ?? [];

  const canOpen = ({ key, access }: TWorkspaceSettingsItem): boolean =>
    allowPermissions(access, EUserPermissionsLevel.WORKSPACE, workspaceSlug) ||
    (BUILT.has(key) && opened.includes(key));

  return { canOpen, isLoading };
};
