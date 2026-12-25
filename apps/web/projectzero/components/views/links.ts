// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { IWorkspaceSidebarNavigationItem } from "@plane/constants";
import { EUserWorkspaceRoles, STATIC_VIEW_TYPES } from "@plane/types";

export const VIEWS_ENTRY: IWorkspaceSidebarNavigationItem = {
  key: "saved_views",
  labelTranslationKey: "pz-views:directory.title",
  href: "/workspace-views/",
  access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER, EUserWorkspaceRoles.GUEST],
  highlight: (pathname, url) => {
    const root = url.replace(/\/$/, "");
    const path = pathname.replace(/\/$/, "");
    return path === root || (path.startsWith(root + "/") && !STATIC_VIEW_TYPES.includes(path.slice(root.length + 1)));
  },
};

export function viewHref(slug: string, id: string, projectId?: string | null) {
  return projectId ? `/${slug}/projects/${projectId}/views/${id}/` : `/${slug}/workspace-views/${id}/`;
}
