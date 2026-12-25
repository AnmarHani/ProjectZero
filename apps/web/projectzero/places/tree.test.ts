// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TNode, TTree } from "@/projectzero/services/place.service";
import {
  dropOf,
  moveRecipients,
  needsConfirmation,
  missingDestination,
  projectsOf,
  reorders,
  holdsPage,
  isMovable,
  moved,
  nodeOf,
  sectionKey,
  stepOf,
  targetsOf,
  typePath,
} from "./tree";

test("The tree names only visible root types and keeps a neutral header while loading", () => {
  assert.equal(sectionKey(), "pz-places:tree");
  assert.equal(sectionKey({ ...tree, projects: [] }), "pz-places:departments");
  assert.equal(sectionKey({ ...tree, departments: [], projects: [node("project", "shared")] }), "pz-places:projects");
  assert.equal(sectionKey({ ...tree, projects: [node("project", "shared")] }), "pz-places:tree");
});

const node = (kind: TNode["kind"], id: string, can: string[] = ["settings", "move"], children?: TNode[]): TNode => ({
  kind,
  id,
  label: id,
  can,
  ...(children && { children }),
});

/** IT, which the person runs, HR, where they only open one project, and Sales, which they run too. */
const tree: TTree = {
  can: ["add_project", "add_folder"],
  departments: [
    {
      id: "it",
      code: "IT",
      label: "IT",
      can: ["add_folder", "add_project", "add_type", "reorder"],
      requests: null,
      children: [
        node(
          "folder",
          "support",
          ["rename", "delete", "add_project", "add_type"],
          [node("type", "laptop"), node("list", "checks")]
        ),
        node("folder", "plans", ["rename", "delete", "move", "add_project", "add_type"], []),
        node("project", "intranet"),
      ],
    },
    { id: "hr", code: "HR", label: "HR", can: [], requests: null, children: [node("project", "salaries", [])] },
    {
      id: "sales",
      code: "SAL",
      label: "Sales",
      can: ["add_project", "add_folder", "reorder"],
      requests: null,
      children: [],
    },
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

test("a type and its folder stay in their department", () => {
  assert.deepEqual(names("laptop"), ["it", "support*", "plans"]);
  assert.deepEqual(names("support"), []);
  assert.deepEqual(names("plans"), ["it*", "sales", "shared"]);
  assert.equal(dropOf(tree, "plans", "support", "inside"), null);
  assert.equal(reorders(tree, stepOf(tree, "plans", 1)!), true);
  assert.equal(reorders(tree, dropOf(tree, "plans", "sales", "inside")!), false);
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

test("a type opens its settings for a manager and its requests for a resolver", () => {
  assert.equal(typePath(node("type", "laptop", [])), "requests?type=laptop");
  assert.equal(typePath(node("type", "laptop")), "request-types/laptop");
});

test("root folders retain one path per project and allow moves only into managed destinations", () => {
  const home = node("folder", "root", ["add_project", "add_list"], [node("list", "weekly")]);
  const other = node("folder", "other", [], [node("project", "read-only", [])]);
  const data = { ...tree, projects: [...tree.projects, home, other] };
  assert.equal(nodeOf(data, "weekly")?.kind, "list");
  assert.equal(dropOf(data, "office", "other", "inside"), null);
  assert.equal(dropOf({ ...data, can: [] }, "intranet", "root", "inside"), null);
  assert.equal(dropOf(data, "intranet", "root", "inside")?.folder, "root");
  assert.deepEqual(
    targetsOf({ ...data, can: [] }, "intranet").map(({ spot }) => spot.department?.id),
    ["it", "it", "it", "sales"]
  );
  assert.equal(dropOf(data, "laptop", "root", "inside"), null);
  const move = dropOf(data, "office", "root", "inside")!;
  assert.deepEqual(move, { kind: "project", id: "office", department: null, folder: "root", before: null });
  const after = moved(data, move);
  assert.deepEqual(
    nodeOf(after, "root")?.children?.map((n) => n.id),
    ["weekly", "office"]
  );
  assert.equal(projectsOf(after).length, projectsOf(data).length);
  assert.deepEqual(new Set(projectsOf(after)), new Set(projectsOf(data)));
  assert.equal(
    after.projects.some((n) => n.id === "office"),
    false
  );
  const out = targetsOf(after, "weekly").find(({ spot }) => !spot.folder && !spot.department)!.move;
  assert.equal(moved(after, out).projects.at(-1)?.id, "weekly");
});

test("folder access can differ from department access", () => {
  const scoped = node("folder", "scoped", ["add_project"], []);
  const data = {
    ...tree,
    departments: [
      ...tree.departments,
      { id: "ops", code: "OPS", label: "Operations", can: [], requests: null, children: [scoped] },
    ],
  };
  assert.equal(dropOf(data, "intranet", "ops", "inside"), null);
  assert.equal(dropOf(data, "intranet", "scoped", "inside")?.folder, "scoped");
  assert.equal(dropOf(data, "intranet", "intranet", "before"), null);
});

test("a person with two sources appears once and people sharing a name stay distinct", () => {
  const grant = {
    who: { kind: "person" as const, id: "a", people: 1, label: "Sam" },
    role: { key: "reader", name: "Reader" },
    source: { kind: "project", place: "Launch" },
  };
  const result = moveRecipients([
    grant,
    { ...grant, source: { kind: "department", place: "Finance" } },
    { ...grant, who: { ...grant.who, id: "b" } },
  ]);
  assert.deepEqual(
    result.map(({ who, grants }) => [who.id, grants.map(({ source }) => source.place)]),
    [
      ["a", ["Launch", "Finance"]],
      ["b", ["Launch"]],
    ]
  );
});

test("A drop with the same people still needs confirmation before statuses change", () => {
  const samePeople = { gain_people: 0, lose_people: 0, labels: null };
  const from = { id: "old", label: "Waiting", group: "blocked" };
  const option = { id: "new", label: "In progress", group: "started" };
  const statuses = {
    set: { id: "set", label: "Support" },
    options: [option],
    map: ["a", "b"].map((id) => ({ project: { id, label: id }, from, to: null, items: 1 })),
  };
  assert.equal(needsConfirmation({ ...samePeople, statuses: null }), false);
  assert.equal(needsConfirmation({ ...samePeople, statuses }), true);
  assert.equal(missingDestination(statuses, { a: { old: "new" } }), true);
  assert.equal(missingDestination(statuses, { a: { old: "new" }, b: { old: "new" } }), false);
});

test("An inherited label going away requires a move preview even with no other changes", () => {
  assert.equal(
    needsConfirmation({
      gain_people: 0,
      lose_people: 0,
      statuses: null,
      labels: {
        stay: [],
        go: [{ id: "old", label: "Internal", project: { id: "project", label: "Work" } }],
        arrive: [],
      },
    }),
    true
  );
});
