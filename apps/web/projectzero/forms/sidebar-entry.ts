// SPDX-License-Identifier: AGPL-3.0-only

import type { IWorkspaceSidebarNavigationItem } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";

/** "Forms" among the person's own pages, for everybody who works here. */
export const FORMS_ENTRY: IWorkspaceSidebarNavigationItem = {
  key: "forms",
  labelTranslationKey: "pz-questionnaires:title",
  href: "/forms/",
  access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER, EUserWorkspaceRoles.GUEST],
  highlight: (pathname: string, url: string) => {
    const page = url.replace(/\/$/, "");
    return pathname === page || pathname.startsWith(`${page}/`);
  },
};
