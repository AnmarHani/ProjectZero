// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { FileOutline } from "@makeplane/propel/icons";
import { EUserPermissions } from "@plane/constants";
import { useHasReports } from "./use-reports";

/** "Reports" at the end of a project's pages, in the sidebar and among the tabs. */
export function useReportsTab(workspaceSlug: string, projectId: string) {
  const isShown = useHasReports(projectId);
  return useMemo(
    () => ({
      i18n_key: "pz-reports:title",
      key: "pz_reports",
      name: "Reports",
      href: `/${workspaceSlug}/projects/${projectId}/reports`,
      icon: FileOutline,
      access: [EUserPermissions.ADMIN, EUserPermissions.MEMBER, EUserPermissions.GUEST],
      shouldRender: isShown,
      sortOrder: 7,
    }),
    [workspaceSlug, projectId, isShown]
  );
}
