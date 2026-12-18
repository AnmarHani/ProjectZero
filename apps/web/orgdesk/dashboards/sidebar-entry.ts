// SPDX-License-Identifier: AGPL-3.0-only

import type { IWorkspaceSidebarNavigationItem } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";

/** "Dashboards" among the person's own pages, for everybody. It takes the place of Analytics. */
export const DASHBOARDS_ENTRY: IWorkspaceSidebarNavigationItem = {
  key: "dashboards",
  labelTranslationKey: "od-dashboards:title",
  href: "/dashboards/",
  access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER, EUserWorkspaceRoles.GUEST],
  highlight: (pathname: string, url: string) => {
    const page = url.replace(/\/$/, "");
    return pathname === page || pathname.startsWith(`${page}/`);
  },
};
