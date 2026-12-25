/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { EPageAccess } from "@plane/constants";
import type { TPartialProject } from "@plane/types";
import { EUserProjectRoles } from "@plane/types";

export {
  DIRECTORY_TABS as DOC_TABS,
  MAX_SEARCH_LENGTH,
  readDirectoryQuery as readDocQuery,
  changeDirectoryQuery as changeDocQuery,
  type TDirectoryTab as TDocTab,
  type TDirectoryQuery as TDocQuery,
} from "../components/directory-query";

type Project = Pick<TPartialProject, "page_view" | "archived_at" | "member_role">;

/** Intersect the visible tree with the active project membership used by the page API. */
export function docProjects(visibleIds: string[], projectById: (id: string) => Project | undefined) {
  const libraries = new Set<string>();
  const destinations = new Set<string>();
  for (const id of visibleIds) {
    const project = projectById(id);
    if (!project?.page_view || project.archived_at || !project.member_role) continue;
    libraries.add(id);
    if (project.member_role === EUserProjectRoles.ADMIN || project.member_role === EUserProjectRoles.MEMBER) {
      destinations.add(id);
    }
  }
  return { libraries, destinations };
}

export type TDocVisibility = "private" | "shared";

export function docPayload(title: string, visibility: TDocVisibility = "private") {
  const name = title.trim();
  if (!name) return null;
  return { name, access: visibility === "shared" ? EPageAccess.PUBLIC : EPageAccess.PRIVATE };
}

export function libraryHref(workspaceSlug: string, projectId: string) {
  return `/${workspaceSlug}/projects/${projectId}/pages/`;
}

export function docHref(workspaceSlug: string, doc: { id: string; project: { id: string } }) {
  return `${libraryHref(workspaceSlug, doc.project.id)}${doc.id}/`;
}
