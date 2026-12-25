// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { departmentTabs } from "./department-tabs";

test("department tabs follow the reader’s permissions and the server’s folder access", () => {
  assert.deepEqual(departmentTabs(["members", "folders"], true, true), [
    "general",
    "folders",
    "working-days",
    "statuses",
    "labels",
  ]);
  assert.deepEqual(departmentTabs(["folders"], true, false), ["general", "folders", "working-days"]);
  assert.deepEqual(departmentTabs(["rename", "members"], false, false), ["general"]);
  assert.deepEqual(departmentTabs([], false, true), ["statuses", "labels"]);
  assert.deepEqual(departmentTabs([], false, false), []);
});
