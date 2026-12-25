// SPDX-License-Identifier: AGPL-3.0-only

import type {
  TMoveLine,
  TMove,
  TMovePreview,
  TMoveStatuses,
  TStatusMap,
  TNode,
  TTree,
  TTreeDepartment,
} from "@/projectzero/services/place.service";

/** A list that things stand in: a department, one of its folders, or the shared projects, which have neither. */
export type TSpot = { department: TTreeDepartment | null; folder: TNode | null; nodes: TNode[] };

/** Where something is dropped, seen from the row below the pointer. */
export type TSide = "before" | "after" | "inside";

/** A single organization already has a header. Label this group by its visible roots. */
export const sectionKey = (tree?: TTree | null) => {
  if (tree?.departments.length && !tree.projects.length) return "pz-places:departments";
  if (tree?.projects.length && !tree.departments.length) return "pz-places:projects";
  return "pz-places:tree";
};

/** A resolver goes straight to the requests of that type. Managers can also open its settings. */
export function typePath(node: TNode) {
  return node.can.includes("settings") ? `request-types/${node.id}` : `requests?type=${node.id}`;
}

const spotsOf = ({ departments, projects }: TTree): TSpot[] => [
  ...departments.flatMap((department) => [
    { department, folder: null, nodes: department.children },
    ...department.children.flatMap((folder) =>
      folder.children ? [{ department, folder, nodes: folder.children }] : []
    ),
  ]),
  { department: null, folder: null, nodes: projects },
  ...projects.flatMap((folder) => (folder.children ? [{ department: null, folder, nodes: folder.children }] : [])),
];

/** Where the person builds request types. */
export const typeSpots = (tree: TTree) =>
  spotsOf(tree).filter(({ department, folder }) => department && (folder ?? department).can.includes("add_type"));

export const spotOf = (tree: TTree, id: string) =>
  spotsOf(tree).find(({ nodes }) => nodes.some((node) => node.id === id));

export const nodeOf = (tree: TTree, id: string) => spotOf(tree, id)?.nodes.find((node) => node.id === id);

/** The projects and lists in it, wherever they are. */
export const projectsOf = (tree: TTree, includeLists = true) =>
  spotsOf(tree).flatMap(({ nodes }) =>
    nodes.filter(({ kind }) => kind === "project" || (includeLists && kind === "list")).map(({ id }) => id)
  );

const isSame = (one: TSpot, other: TSpot) =>
  one.department?.id === other.department?.id && one.folder?.id === other.folder?.id;

/** A reorder stays in its parent. Crossing a boundary requires permission at both ends. */
function mayGo(tree: TTree, node: TNode, from: TSpot, to: TSpot): boolean {
  if (isSame(from, to)) return !!to.department?.can.includes("reorder");
  if (!node.can.includes("move")) return false;
  if (from.department && !to.department && !tree.can.includes("add_project")) return false;
  if (node.kind === "folder" && to.folder) return false;
  if (node.kind === "type" && from.department?.id !== to.department?.id) return false;
  const action = node.kind === "type" ? "add_type" : node.kind === "folder" ? "add_folder" : "add_project";
  return (to.folder ?? to.department ?? tree).can.includes(action);
}

export function reorders(tree: TTree, to: TMove) {
  const from = spotOf(tree, to.id);
  return !!from && (from.department?.id ?? null) === to.department && (from.folder?.id ?? null) === to.folder;
}

const moveTo = ({ kind, id }: TNode, { department, folder }: TSpot, before?: string): TMove => ({
  kind,
  id,
  department: department?.id ?? null,
  folder: folder?.id ?? null,
  before: before ?? null,
});

/** Where the person may put it, with the place where it is now. Empty if it can go nowhere else. */
export function targetsOf(tree: TTree, id: string): { spot: TSpot; isHere: boolean; move: TMove }[] {
  const from = spotOf(tree, id);
  const node = nodeOf(tree, id);
  if (!from || !node) return [];
  const found = spotsOf(tree)
    .map((spot) => ({ spot, isHere: isSame(from, spot), move: moveTo(node, spot) }))
    .filter(({ spot, isHere }) => isHere || mayGo(tree, node, from, spot));
  return found.length > 1 ? found : [];
}

/** One place up (-1) or down (1) among what is beside it. Null at the end, or if the person may not change the order. */
export function stepOf(tree: TTree, id: string, by: -1 | 1): TMove | null {
  const from = spotOf(tree, id);
  if (!from?.department?.can.includes("reorder")) return null;
  const at = from.nodes.findIndex((node) => node.id === id);
  if (!from.nodes[at + by]) return null;
  return moveTo(from.nodes[at], from, from.nodes[by < 0 ? at - 1 : at + 2]?.id);
}

/** Whether the person may put it anywhere at all. */
export const isMovable = (tree: TTree, id: string) =>
  targetsOf(tree, id).length > 0 || !!stepOf(tree, id, -1) || !!stepOf(tree, id, 1);

/** What dropping `id` on the row of `targetId` does. `inside` is into that folder or department, at its end. */
export function dropOf(tree: TTree, id: string, targetId: string, side: TSide): TMove | null {
  const from = spotOf(tree, id);
  const node = nodeOf(tree, id);
  const to =
    side === "inside"
      ? spotsOf(tree).find(({ department, folder }) => (folder ?? department)?.id === targetId)
      : spotOf(tree, targetId);
  if (!from || !node || !to || id === targetId || !mayGo(tree, node, from, to)) return null;
  // Root projects use the viewer's own order.
  if (!to.department && !to.folder) return moveTo(node, to);

  const others = to.nodes.filter((other) => other.id !== id);
  const target = others.findIndex((other) => other.id === targetId);
  const before = side === "inside" ? undefined : others[side === "before" ? target : target + 1]?.id;
  const isThere = isSame(from, to) && from.nodes[from.nodes.indexOf(node) + 1]?.id === before;
  return isThere ? null : moveTo(node, to, before);
}

/** The tree as it is after a move, to show it before the server has answered. */
export function moved(tree: TTree, { id, department, folder, before }: TMove): TTree {
  const node = nodeOf(tree, id);
  if (!node) return tree;
  const put = (nodes: TNode[], isHere: boolean) => {
    const others = nodes.filter((other) => other.id !== id);
    if (isHere) others.splice(before ? others.findIndex((other) => other.id === before) : others.length, 0, node);
    return others;
  };
  return {
    ...tree,
    departments: tree.departments.map((one) => ({
      ...one,
      children: put(
        one.children.map((child) =>
          child.children ? { ...child, children: put(child.children, child.id === folder) } : child
        ),
        one.id === department && !folder
      ),
    })),
    projects: put(
      tree.projects.map((child) =>
        child.children ? { ...child, children: put(child.children, child.id === folder) } : child
      ),
      !department && !folder
    ),
  };
}

/** Whether the page at this address belongs to one of them. */
export const holdsPage = (nodes: TNode[], pathname: string): boolean =>
  nodes.some(({ id, children }) => pathname.includes(id) || holdsPage(children ?? [], pathname));

/** A person can retain access through several roles. Keep every visible reason under one name. */
export function moveRecipients(lines: TMoveLine[]) {
  const recipients = new Map<string, { key: string; who: TMoveLine["who"]; grants: TMoveLine[] }>();
  for (const [index, line] of lines.entries()) {
    const { who } = line;
    const key = who.kind === "person" && who.id ? "person:" + who.id : "row:" + index;
    const row = recipients.get(key) ?? { key, who, grants: [] as TMoveLine[] };
    row.grants.push(line);
    recipients.set(key, row);
  }
  return [...recipients.values()];
}

export function needsConfirmation(preview: Pick<TMovePreview, "gain_people" | "lose_people" | "statuses" | "labels">) {
  return Boolean(preview.gain_people || preview.lose_people || preview.statuses || preview.labels);
}

export function missingDestination(statuses: TMoveStatuses, chosen?: TStatusMap) {
  return statuses.map.some(({ project, from, to }) => !to && !chosen?.[project.id]?.[from.id]);
}
