// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { ETabIndices, TAB_INDEX_MAP } from "@plane/constants";
import { getTabIndex } from "@plane/utils";

test("the work item form follows the document order alongside the AI and custom field controls", () => {
  for (const mobile of [false, true]) {
    const { getIndex } = getTabIndex(ETabIndices.ISSUE_FORM, mobile);
    for (const key of TAB_INDEX_MAP[ETabIndices.ISSUE_FORM]) assert.equal(getIndex(key), undefined);
  }
});

test("the independent intake form retains its desktop order", () => {
  assert.equal(getTabIndex(ETabIndices.INTAKE_ISSUE_FORM).getIndex("name"), 1);
  assert.equal(getTabIndex(ETabIndices.INTAKE_ISSUE_FORM, true).getIndex("name"), undefined);
});
