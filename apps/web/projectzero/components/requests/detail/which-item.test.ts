// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { requestHref, whichItem } from "./which-item";

test("the code of a project the person is in is Plane's, however it is written", () => {
  assert.equal(whichItem("WEB", ["APP", "WEB"]), "plane");
  assert.equal(whichItem("web", ["APP", "WEB"]), "plane");
});

test("any other code is asked for: a department, a project of others, one that does not exist", () => {
  assert.equal(whichItem("IT", ["APP", "WEB"]), "ask");
  assert.equal(whichItem("WE", ["WEB"]), "ask");
  assert.equal(whichItem("XX", []), "ask");
});

test("the address of a request", () => {
  assert.equal(requestHref("company", "IT-142"), "/company/browse/IT-142/");
});
