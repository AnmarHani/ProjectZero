// SPDX-License-Identifier: AGPL-3.0-only

import { projectsOf } from "../places/tree";
import type { TNewPlace, TNode, TTree, TTreeDepartment } from "@/projectzero/services/place.service";
import type { TTarget, TTemplate } from "@/projectzero/services/template.service";

/** Lists accept work items, never cycles. Wait for the tree before offering a cycle destination. */
export function templateProjects(
  kind: TTemplate["kind"],
  tree: TTree | undefined,
  writable: Record<string, number> | null
) {
  const projects = kind === "cycle" ? new Set(tree ? projectsOf(tree, false) : []) : null;
  return new Set(Object.keys(writable ?? {}).filter((id) => !projects || projects.has(id)));
}

/** The groups of the list, in this order. */
export const GROUPS = ["here", "department", "organization", "shared", "mine", "examples"] as const;
export type TGroup = (typeof GROUPS)[number];

export type TPlaceOf = { department: TTreeDepartment | null; folder: TNode | null };

/** The department and the folder a project stands in, as far as the reader's tree shows them. */
export function placeOf(tree: TTree | undefined, projectId: string | null): TPlaceOf {
  for (const department of tree?.departments ?? [])
    for (const node of department.children) {
      if (node.id === projectId) return { department, folder: null };
      if (node.kind === "folder" && node.children?.some((child) => child.id === projectId))
        return { department, folder: node };
    }
  const folder = tree?.projects.find(
    (node) => node.kind === "folder" && node.children?.some((child) => child.id === projectId)
  );
  return { department: null, folder: folder ?? null };
}

/** Where a template is shared that matters here first, then whose it is. */
export function groupOf(template: TTemplate, projectId: string | null, place: TPlaceOf): TGroup {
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

/** The department and the folder of a new project, by their IDs, as the reader's tree names them. */
export function placeAt(tree: TTree | undefined, departmentId?: string | null, folderId?: string | null): TPlaceOf {
  const department = tree?.departments.find(({ id }) => id === departmentId) ?? null;
  const nodes = departmentId ? department?.children : tree?.projects;
  const folder = nodes?.find((node) => node.kind === "folder" && node.id === folderId) ?? null;
  return { department, folder };
}

const ORGANIZATION = "organization";

/** The places where this kind of work may be added, as the destination picker shows them. */
export function templateDestinations(tree: TTree | undefined, kind: TNewPlace["kind"], shared: string) {
  if (!tree) return [];
  const word = `add_${kind}`;
  return [
    ...(tree.can.includes(word) ? [{ value: ORGANIZATION, label: shared }] : []),
    ...tree.projects
      .filter((node) => node.kind === "folder" && node.can.includes(word))
      .map((folder) => ({ value: `folder:${folder.id}`, label: folder.label })),
    ...tree.departments.flatMap((department) => [
      ...(department.can.includes(word) ? [{ value: `department:${department.id}`, label: department.label }] : []),
      ...department.children
        .filter((node) => node.kind === "folder" && node.can.includes(word))
        .map((folder) => ({ value: `folder:${folder.id}`, label: `${department.label} / ${folder.label}` })),
    ]),
  ];
}

export function initialTemplateDestination(place: Partial<TNewPlace> | undefined) {
  if (!place) return undefined;
  if (place.folder) return `folder:${place.folder}`;
  return place.department ? `department:${place.department}` : ORGANIZATION;
}

export function availableTemplateDestination(
  destinations: ReturnType<typeof templateDestinations>,
  selected: string | null
): string | null {
  return selected && destinations.some(({ value }) => value === selected) ? selected : null;
}

export function templateTarget(place: string, kind: TNewPlace["kind"]): TTarget {
  const [scope, id] = place.split(":");
  if (scope === "department") return { department: id, kind };
  if (scope === "folder") return { folder: id, kind };
  return { kind };
}
