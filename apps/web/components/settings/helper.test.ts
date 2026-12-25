// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { getProjectActivePath } from "./helper";

test("project settings resolve the root, individual and nested feature page labels", () => {
  const base = "/cedar/settings/projects/one-project";
  assert.equal(getProjectActivePath(base + "/"), "common.general");
  assert.equal(getProjectActivePath(base + "/states/"), "pz-settings:pages.statuses");
  assert.equal(getProjectActivePath(base + "/features/cycles/"), "project_settings.features.cycles.short_title");
  assert.equal(getProjectActivePath(base + "/features/intake"), "project_settings.features.intake.short_title");
  assert.equal(getProjectActivePath(base + "/features/missing/"), undefined);
});
