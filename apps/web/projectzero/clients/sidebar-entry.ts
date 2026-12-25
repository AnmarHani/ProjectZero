// SPDX-License-Identifier: AGPL-3.0-only

import type { IWorkspaceSidebarNavigationItem } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";
import type { TMe } from "@/projectzero/services/me.service";

/** "Clients" at the end of "More". */
export const CLIENTS_ITEM: IWorkspaceSidebarNavigationItem = {
  key: "pz_clients",
  labelTranslationKey: "pz-clients:title",
  href: "/clients/",
  access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER, EUserWorkspaceRoles.GUEST],
  highlight: (pathname: string, url: string) => pathname.startsWith(url),
};

/** Who manages clients, and whoever may open a project, which may be done for a client. The page shows each only
 * what they may read. */
export function maySeeClients(me: TMe | undefined): boolean {
  if (!me) return false;
  const { organization, projects } = me.permissions;
  return organization.includes("org.clients.manage") || Object.values(projects).some((held) => held.length > 0);
}
