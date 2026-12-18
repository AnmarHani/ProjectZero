// SPDX-License-Identifier: AGPL-3.0-only

import type { TTree } from "@/orgdesk/services/place.service";
import type { TTemplate } from "@/orgdesk/services/template.service";

/** The groups of the list, in this order (design-ui 11.14, "Using a template once"). */
export const GROUPS = ["here", "department", "organization", "shared", "mine", "examples"] as const;
export type TGroup = (typeof GROUPS)[number];

/** The department and the folder a project stands in, as far as the reader's tree shows them. */
export function placeOf(tree: TTree | undefined, projectId: string | null) {
  for (const department of tree?.departments ?? [])
    for (const node of department.children) {
      if (node.id === projectId) return { department, folder: null };
      if (node.kind === "folder" && node.children?.some((child) => child.id === projectId))
        return { department, folder: node };
    }
  return { department: null, folder: null };
}

/** Where a template is shared that matters here first, then whose it is. */
export function groupOf(template: TTemplate, projectId: string | null, place: ReturnType<typeof placeOf>): TGroup {
  const { places } = template.sharing;
  if (places.some(({ kind, id }) => kind === "project" && id === projectId)) return "here";
  if (
    places.some(
      ({ kind, id }) =>
        (kind === "department" && id === place.department?.id) || (kind === "folder" && id === place.folder?.id)
    )
  )
    return "department";
  if (places.some(({ kind }) => kind === "organization")) return "organization";
  if (template.mine) return "mine";
  return template.example ? "examples" : "shared";
}
