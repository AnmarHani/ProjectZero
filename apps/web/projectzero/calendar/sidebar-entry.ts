// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { IWorkspaceSidebarNavigationItem } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";

export const MEETINGS_ENTRY: IWorkspaceSidebarNavigationItem = {
  key: "meetings",
  labelTranslationKey: "pz-calendar:title",
  href: "/meetings/",
  access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER, EUserWorkspaceRoles.GUEST],
  highlight: (pathname: string, url: string) => pathname.replace(/\/$/, "") === url.replace(/\/$/, ""),
};
