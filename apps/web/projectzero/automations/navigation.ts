// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { IWorkspaceSidebarNavigationItem } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";
import { useAccess } from "@/projectzero/store/use-access";
export const AUTOMATIONS_ENTRY: IWorkspaceSidebarNavigationItem = {
  key: "automations",
  labelTranslationKey: "pz-automation:title",
  href: "/automations/",
  access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER, EUserWorkspaceRoles.GUEST],
  highlight: (pathname, url) => `${pathname}/`.startsWith(`${url.replace(/\/$/, "")}/`),
};

/** Whether the reader manages the automations of a project, or of any place at all. */
export function useManagesRules(project?: string) {
  const { me, can } = useAccess();
  if (project) return can("project.automation.manage", { project });
  const { projects = {}, departments = {} } = me?.permissions ?? {};
  return (
    can("org.settings.manage") ||
    Object.values(projects).some((permissions) => permissions.includes("project.automation.manage")) ||
    Object.values(departments).some((permissions) => permissions.includes("dept.settings.manage"))
  );
}
