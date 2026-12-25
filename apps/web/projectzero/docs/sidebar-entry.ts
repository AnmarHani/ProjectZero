/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { IWorkspaceSidebarNavigationItem } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";

export const DOCS_ENTRY: IWorkspaceSidebarNavigationItem = {
  key: "docs",
  labelTranslationKey: "pz-docs:title",
  href: "/docs/",
  access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER, EUserWorkspaceRoles.GUEST],
  highlight: (pathname: string, url: string) => pathname.replace(/\/$/, "") === url.replace(/\/$/, ""),
};
