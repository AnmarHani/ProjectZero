// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { othersTabs } from "./others-tabs";

const keys = (isAuthorized: boolean, mayExplain: boolean) => othersTabs(isAuthorized, mayExplain).map(({ key }) => key);

test("another person's page has the tab Access only for whoever may see why people have access", () => {
  assert.deepEqual(keys(false, false), ["summary"]);
  assert.deepEqual(keys(true, false), ["summary", "assigned", "created", "subscribed", "activity"]);
  assert.deepEqual(keys(true, true), ["summary", "assigned", "created", "subscribed", "activity", "access"]);
});
