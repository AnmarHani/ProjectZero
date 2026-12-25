// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import test from "node:test";
import { pictureAddress } from "./picture";
const key = "9f7d32b9-e7de-4b85-bd58-1032030b6df9";
const origin = "https://cedar.example";
test("description and comment pictures resolve through this item's endpoint", () => {
  const address = origin + "/api/pz/items/WEB-1/?picture=" + key;
  assert.equal(pictureAddress("WEB-1", key, origin), address);
  assert.equal(pictureAddress("WEB-1", `/api/assets/v2/workspaces/north/projects/project/${key}/`, origin), address);
});
test("stored URLs cannot send an emergency reader to a third party", () => {
  assert.equal(pictureAddress("WEB-1", "https://external.example/image.png", origin), undefined);
  assert.equal(pictureAddress("WEB-1", "data:abc", origin), undefined);
  assert.equal(
    pictureAddress("WEB-1", "https://external.example/" + key, origin),
    origin + "/api/pz/items/WEB-1/?picture=" + key
  );
});
