// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TNode, TTree } from "@/orgdesk/services/place.service";
import { dropOf, holdsPage, isMovable, moved, nodeOf, stepOf, targetsOf, withPages } from "./tree";

const node = (kind: TNode["kind"], id: string, can: string[] = ["settings", "move"], children?: TNode[]): TNode => ({
  kind,
  id,
  label: id,
  can,
  ...(children && { children }),
});

/** IT, which the person runs, HR, where they only open one project, and Sales, which they run too. */
const tree: TTree = {
  can: [],
  departments: [
    {
      id: "it",
      code: "IT",
      label: "IT",
      can: ["add_folder", "reorder"],
      requests: null,
      children: [
        node("folder", "support", ["rename", "delete"], [node("type", "laptop"), node("list", "checks")]),
        node("folder", "plans", ["rename", "delete"], []),
        node("project", "intranet"),
      ],
    },
    { id: "hr", code: "HR", label: "HR", can: [], requests: null, children: [node("project", "salaries", [])] },
    { id: "sales", code: "SAL", label: "Sales", can: ["reorder"], requests: null, children: [] },
  ],
  projects: [node("project", "office"), node("project", "party", [])],
};

/** The IDs in the department or folder `id`. */
const inside = ({ departments }: TTree, id: string) => {
  const folders = departments.flatMap(({ children }) => children);
  return [...departments, ...folders].find((one) => one.id === id)?.children?.map((child) => child.id);
};

const names = (id: string) =>
  targetsOf(tree, id).map(
    ({ spot, isHere }) => `${(spot.folder ?? spot.department)?.id ?? "shared"}${isHere ? "*" : ""}`
  );

test("a project may go to every department that the person runs, and out of them", () => {
  assert.deepEqual(names("intranet"), ["it*", "support", "plans", "sales", "shared"]);
  assert.deepEqual(names("office"), ["it", "support", "plans", "sales", "shared*"]);
});

test("a type stays in its department, a folder stays where it is", () => {
  assert.deepEqual(names("laptop"), ["it", "support*", "plans"]);
  assert.deepEqual(names("support"), []);
});

test("without the right to move it there is no place to go to", () => {
  assert.deepEqual(names("salaries"), []);
  assert.deepEqual(names("party"), []);
  assert.equal(isMovable(tree, "salaries"), false);
  assert.equal(isMovable(tree, "support"), true);
});

test("a step up or down goes past one neighbour and stops at the end", () => {
  assert.equal(stepOf(tree, "support", -1), null);
  assert.deepEqual(stepOf(tree, "support", 1), {
    kind: "folder",
    id: "support",
    department: "it",
    folder: null,
    before: "intranet",
  });
  assert.equal(stepOf(tree, "plans", 1)?.before, null);
  assert.equal(stepOf(tree, "intranet", 1), null);
  assert.equal(stepOf(tree, "checks", -1)?.before, "laptop");
  assert.equal(stepOf(tree, "office", 1), null);
});

test("dropping above, below and into a folder", () => {
  const drop = (id: string, target: string, side: "before" | "after" | "inside") => {
    const move = dropOf(tree, id, target, side);
    return move && [move.department, move.folder, move.before];
  };
  assert.deepEqual(drop("intranet", "support", "before"), ["it", null, "support"]);
  assert.deepEqual(drop("intranet", "support", "inside"), ["it", "support", null]);
  assert.deepEqual(drop("intranet", "laptop", "after"), ["it", "support", "checks"]);
  assert.deepEqual(drop("laptop", "it", "inside"), ["it", null, null]);
  assert.deepEqual(drop("office", "sales", "inside"), ["sales", null, null]);
  // Where it is already, on itself, and where it may not go.
  assert.equal(drop("plans", "support", "after"), null);
  assert.equal(drop("plans", "intranet", "before"), null);
  assert.equal(drop("intranet", "it", "inside"), null);
  assert.equal(drop("support", "support", "before"), null);
  assert.equal(drop("support", "plans", "inside"), null);
  assert.equal(drop("laptop", "sales", "inside"), null);
  assert.equal(drop("intranet", "salaries", "before"), null);
  assert.equal(drop("salaries", "intranet", "before"), null);
});

test("the tree after a move, which takes a folder with all that is in it", () => {
  const go = (id: string, target: string, side: "before" | "after" | "inside") =>
    moved(tree, dropOf(tree, id, target, side)!);
  assert.deepEqual(inside(go("intranet", "laptop", "after"), "support"), ["laptop", "intranet", "checks"]);
  assert.deepEqual(inside(go("intranet", "laptop", "after"), "it"), ["support", "plans"]);
  const turned = go("support", "intranet", "after");
  assert.deepEqual(inside(turned, "it"), ["plans", "intranet", "support"]);
  assert.deepEqual(inside(turned, "support"), ["laptop", "checks"]);
  const out = moved(tree, { kind: "project", id: "intranet", department: null, folder: null, before: null });
  assert.deepEqual(
    out.projects.map(({ id }) => id),
    ["office", "party", "intranet"]
  );
  assert.equal(nodeOf(out, "intranet")?.label, "intranet");
});

test("a place knows the page that belongs to something in it", () => {
  assert.equal(holdsPage(tree.departments[0].children, "/acme/departments/IT/request-types/laptop"), true);
  assert.equal(holdsPage(tree.departments[1].children, "/acme/departments/IT/request-types/laptop"), false);
});

test("a type without a page for the person is left out, and the folder that held nothing else", () => {
  const ofResolver = node("folder", "support", [], [node("type", "laptop", [])]);
  const shown = withPages({ ...tree, departments: [{ ...tree.departments[1], children: [ofResolver] }] });
  assert.deepEqual(inside(shown, "hr"), []);
  assert.deepEqual(inside(withPages(tree), "it"), ["support", "plans", "intranet"]);
});
