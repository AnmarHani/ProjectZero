// SPDX-License-Identifier: AGPL-3.0-only

import {
  AccessAndRolesOutline,
  AiStarOneOutline,
  AuditLogsOutline,
  AutomationsOutline,
  CheckDoneOutline,
  CodeOutline,
  CopyOutline,
  HierarchyOutline,
  IntegrationsOutline,
  LabelsOutline,
  LogInOutline,
  MailOutline,
  ServerOutline,
  StateOutline,
  UnlockedOutline,
} from "@makeplane/propel/icons";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import { EUserPermissionsLevel } from "@plane/constants";
import type { TProjectZeroSettingsPage, TWorkspaceSettingsItem, TWorkspaceSettingsTabs } from "@plane/types";
import { useUserPermissions } from "@/hooks/store/user";
import { useAccess } from "@/projectzero/store/use-access";

export const PROJECTZERO_SETTINGS_ICONS: Record<TProjectZeroSettingsPage, IconGlyph> = {
  "setup-guide": CheckDoneOutline,
  departments: HierarchyOutline,
  statuses: StateOutline,
  labels: LabelsOutline,
  roles: AccessAndRolesOutline,
  "sign-in": LogInOutline,
  email: MailOutline,
  ai: AiStarOneOutline,
  "connected-apps": IntegrationsOutline,
  automations: AutomationsOutline,
  "audit-log": AuditLogsOutline,
  "emergency-access": UnlockedOutline,
  api: CodeOutline,
  server: ServerOutline,
  jobs: CopyOutline,
};

/** A page joins this list together with its route, so that nobody opens an empty one. */
const BUILT = new Set<TWorkspaceSettingsTabs>([
  "setup-guide",
  "departments",
  "statuses",
  "labels",
  "roles",
  "sign-in",
  "email",
  "ai",
  "connected-apps",
  "automations",
  "audit-log",
  "emergency-access",
  "api",
  "server",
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
