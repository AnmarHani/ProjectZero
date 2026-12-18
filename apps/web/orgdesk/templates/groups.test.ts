// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TTree } from "../services/place.service";
import type { TTemplate, TTemplatePlaceKind } from "../services/template.service";
import { groupOf, placeOf } from "./groups";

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
