// SPDX-License-Identifier: AGPL-3.0-only

import type { TMove, TNode, TTree, TTreeDepartment } from "@/orgdesk/services/place.service";

/** A list that things stand in: a department, one of its folders, or the shared projects, which have neither. */
export type TSpot = { department: TTreeDepartment | null; folder: TNode | null; nodes: TNode[] };

/** Where something is dropped, seen from the row below the pointer. */
export type TSide = "before" | "after" | "inside";

const withPage = (nodes: TNode[]): TNode[] =>
  nodes
    .filter(({ kind, can }) => kind !== "type" || can.includes("settings"))
    .map((node) => (node.children ? Object.assign({}, node, { children: withPage(node.children) }) : node))
    .filter(({ children, can }) => !children || children.length > 0 || can.length > 0);

/**
 * Without the request types that have no page for this person, and the folders that are empty then. A page for those
 * who only resolve comes with the Requests page of a department.
 */
export const withPages = (tree: TTree): TTree => ({
  ...tree,
  departments: tree.departments.map((one) => ({ ...one, children: withPage(one.children) })),
});

const spotsOf = ({ departments, projects }: TTree): TSpot[] => [
  ...departments.flatMap((department) => [
    { department, folder: null, nodes: department.children },
    ...department.children.flatMap((folder) =>
      folder.children ? [{ department, folder, nodes: folder.children }] : []
    ),
  ]),
  { department: null, folder: null, nodes: projects },
];

const spotOf = (tree: TTree, id: string) => spotsOf(tree).find(({ nodes }) => nodes.some((node) => node.id === id));

export const nodeOf = (tree: TTree, id: string) => spotOf(tree, id)?.nodes.find((node) => node.id === id);

/** The projects and lists in it, wherever they are. */
export const projectsOf = (tree: TTree) =>
  spotsOf(tree).flatMap(({ nodes }) =>
    nodes.filter(({ kind }) => kind === "project" || kind === "list").map(({ id }) => id)
  );

const isSame = (one: TSpot, other: TSpot) =>
  one.department?.id === other.department?.id && one.folder?.id === other.folder?.id;

/** As the server has it: folders and types stay in their department, and shared projects have no order in common. */
function mayGo(node: TNode, from: TSpot, to: TSpot): boolean {
  if (to.department && !to.department.can.includes("reorder")) return false;
  if (isSame(from, to)) return !!to.department;
  if (node.kind === "type" && from.department?.id !== to.department?.id) return false;
  return node.can.includes("move");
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
    .filter(({ spot, isHere }) => isHere || mayGo(node, from, spot));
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
  if (!from || !node || !to || id === targetId || !mayGo(node, from, to)) return null;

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
    projects: put(tree.projects, !department),
  };
}

/** Whether the page at this address belongs to one of them. */
export const holdsPage = (nodes: TNode[], pathname: string): boolean =>
  nodes.some(({ id, children }) => pathname.includes(id) || holdsPage(children ?? [], pathname));
