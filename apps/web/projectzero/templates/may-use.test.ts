// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TMe } from "../services/me.service";
import { mayUseTemplates } from "./may-use";

const holding = (permissions: Partial<TMe["permissions"]>) =>
  ({ permissions: { organization: [], departments: {}, projects: {}, ...permissions } }) as unknown as TMe;

test("templates show for whoever may make work somewhere", () => {
  assert.equal(mayUseTemplates(undefined), false);
  assert.equal(mayUseTemplates(holding({})), false);
  assert.equal(mayUseTemplates(holding({ projects: { p: ["project.read"] } })), false);
  assert.equal(mayUseTemplates(holding({ projects: { p: ["project.read", "project.items.write"] } })), true);
  assert.equal(mayUseTemplates(holding({ departments: { d: ["project.items.write"] } })), true);
  assert.equal(mayUseTemplates(holding({ folders: { f: ["dept.structure.manage"] } })), true);
  assert.equal(mayUseTemplates(holding({ folders: { f: ["dept.access.grant"] } })), false);
  assert.equal(mayUseTemplates(holding({ organization: ["org.project.create"] })), true);
});
