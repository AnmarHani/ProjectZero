// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TTree } from "../services/place.service";
import type { TTemplate, TTemplatePlaceKind } from "../services/template.service";
import {
  availableTemplateDestination,
  groupOf,
  initialTemplateDestination,
  placeAt,
  placeOf,
  templateDestinations,
  templateProjects,
  templateTarget,
} from "./groups";

const tree = {
  can: [],
  projects: [],
  departments: [
    {
      id: "hr",
      code: "HR",
      label: "People",
      can: [],
      requests: null,
      children: [
        { kind: "project", id: "p1", label: "Hiring", can: [] },
        {
          kind: "folder",
          id: "f1",
          label: "Onboarding",
          can: [],
          children: [{ kind: "list", id: "p2", label: "New staff", can: [] }],
        },
      ],
    },
  ],
} as TTree;

const template = (one: Partial<TTemplate> & { places?: TTemplate["sharing"]["places"] }) =>
  ({
    mine: false,
    example: false,
    sharing: { state: "shared", reach: null, audience: [], places: one.places ?? [] },
    ...one,
  }) as TTemplate;

const at = (kind: TTemplatePlaceKind, id: string) => [{ kind, id, label: "" }];

test("a project is found in its department, or in a folder of it", () => {
  assert.equal(placeOf(tree, "p1").department?.id, "hr");
  assert.equal(placeOf(tree, "p1").folder, null);
  assert.equal(placeOf(tree, "p2").folder?.id, "f1");
  assert.deepEqual(placeOf(tree, "elsewhere"), { department: null, folder: null });
  assert.deepEqual(placeOf(undefined, "p1"), { department: null, folder: null });
});

test("a template is listed first where it is shared nearest to the project", () => {
  const place = placeOf(tree, "p2");
  assert.equal(groupOf(template({ places: at("project", "p2"), mine: true }), "p2", place), "here");
  assert.equal(groupOf(template({ places: at("folder", "f1") }), "p2", place), "department");
  assert.equal(groupOf(template({ places: at("department", "hr") }), "p2", place), "department");
  assert.equal(groupOf(template({ places: at("department", "finance") }), "p2", place), "shared");
  assert.equal(groupOf(template({ places: at("organization", "") }), "p2", place), "organization");
  assert.equal(groupOf(template({ mine: true }), "p2", place), "mine");
  assert.equal(groupOf(template({ example: true }), "p2", place), "examples");
});

const sharedTree: TTree = {
  ...tree,
  can: ["add_project", "add_list"],
  projects: [
    {
      kind: "folder",
      id: "portfolio",
      label: "Portfolio",
      can: ["add_project", "add_list"],
      children: [{ kind: "list", id: "roadmap", label: "Roadmap", can: [] }],
    },
    { kind: "folder", id: "reader-only", label: "Read only", can: [] },
  ],
};

test("project and list templates can target a shared folder with the corresponding create permission", () => {
  assert.deepEqual(templateDestinations(sharedTree, "list", "Shared"), [
    { value: "organization", label: "Shared" },
    { value: "folder:portfolio", label: "Portfolio" },
  ]);
  const folderManager = { ...sharedTree, can: [] };
  const options = templateDestinations(folderManager, "project", "Shared");
  assert.deepEqual(options, [{ value: "folder:portfolio", label: "Portfolio" }]);
  const selected = initialTemplateDestination({ folder: "portfolio", department: null, kind: "project" });
  assert.equal(availableTemplateDestination(options, selected ?? null), "folder:portfolio");
  assert.deepEqual(templateTarget("folder:portfolio", "project"), { folder: "portfolio", kind: "project" });
});

test("an unavailable destination cannot fall back to the organization even when it is the only option", () => {
  const selected = initialTemplateDestination({ folder: "portfolio", department: null, kind: "list" });
  const options = templateDestinations({ ...sharedTree, projects: [] }, "list", "Shared");
  assert.deepEqual(options, [{ value: "organization", label: "Shared" }]);
  assert.equal(availableTemplateDestination(options, selected ?? null), null);
  assert.equal(availableTemplateDestination(options, "organization"), "organization");
});

test("the template picker recognizes the shared folder of the destination and of an existing list", () => {
  assert.equal(placeAt(sharedTree, null, "portfolio").folder?.id, "portfolio");
  assert.equal(placeOf(sharedTree, "roadmap").folder?.id, "portfolio");
  assert.equal(
    groupOf(template({ places: at("folder", "portfolio") }), null, placeAt(sharedTree, null, "portfolio")),
    "department"
  );
});

test("cycle destinations require write access and a project, even in a folder", () => {
  const writable = { p1: 20, p2: 20, roadmap: 20 };
  assert.deepEqual([...templateProjects("cycle", sharedTree, writable)], ["p1"]);
  assert.equal(templateProjects("cycle", undefined, writable).size, 0);
  assert.equal(templateProjects("cycle", sharedTree, { p2: 20 }).size, 0);
  assert.deepEqual([...templateProjects("work_item", sharedTree, writable)], ["p1", "p2", "roadmap"]);
});
