// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { projectPlanPeople } from "./project-plan";

const creator = { id: "creator", display_name: "Creator" };
const manager = { id: "manager", display_name: "Manager" };
const editor = { id: "editor", display_name: "Editor" };
const project = { name: "Orchard", identifier: "ORC" };

test("the preview labels the selected lead and counts only the people who will be editors", () => {
  assert.deepEqual(
    projectPlanPeople({ project: { ...project, lead: manager.id }, adds_members: [manager, editor] }, creator),
    {
      lead: manager.display_name,
      editors: [editor],
    }
  );
  assert.deepEqual(projectPlanPeople({ project: { ...project, lead: creator.id }, adds_members: [editor] }, creator), {
    lead: creator.display_name,
    editors: [editor],
  });
  assert.deepEqual(projectPlanPeople({ project: { ...project, lead: null }, adds_members: [editor] }, creator), {
    lead: undefined,
    editors: [editor],
  });
});
