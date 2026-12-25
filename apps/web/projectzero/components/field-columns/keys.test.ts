// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { ISSUE_DISPLAY_PROPERTIES_KEYS } from "@plane/constants";
import { getComputedDisplayProperties } from "@plane/utils";
import { fieldIdOf, isFieldKey, shownFieldKeys } from "./keys";

const fields = ["price", "size", "reason"].map((id) => ({ id }));
const planeOn = Object.fromEntries(ISSUE_DISPLAY_PROPERTIES_KEYS.map((key) => [key, true]));

test("a key of a field that is gone or that the person may not see is skipped", () => {
  const shown = shownFieldKeys({ customproperty_price: true, customproperty_deleted: true }, fields);
  assert.deepEqual(shown, ["customproperty_price"]);
});

test("the order is that of the field list, not that of the saved keys", () => {
  const shown = shownFieldKeys({ customproperty_reason: true, customproperty_price: true }, fields);
  assert.deepEqual(shown, ["customproperty_price", "customproperty_reason"]);
});

test("only a field that is switched on is shown", () => {
  assert.deepEqual(shownFieldKeys({ customproperty_price: false }, fields), []);
  assert.deepEqual(shownFieldKeys(undefined, fields), []);
});

test("Plane's sixteen keys are never taken for fields", () => {
  assert.equal(ISSUE_DISPLAY_PROPERTIES_KEYS.length, 16);
  assert.ok(ISSUE_DISPLAY_PROPERTIES_KEYS.every((key) => !isFieldKey(key)));
  assert.deepEqual(shownFieldKeys(planeOn, [{ id: "key" }, { id: "state" }]), []);
  assert.equal(fieldIdOf("customproperty_price"), "price");
});

test("loading the display properties keeps the fields and leaves Plane's sixteen keys as they were", () => {
  const saved = { ...planeOn, state: false, customproperty_price: true, customproperty_size: false, other: true };
  const loaded = getComputedDisplayProperties(saved as never) as Record<string, boolean>;
  assert.equal(loaded.customproperty_price, true);
  assert.equal(loaded.customproperty_size, false);
  assert.equal(loaded.other, undefined);
  assert.deepEqual(
    Object.keys(loaded).filter((key) => !isFieldKey(key)),
    Object.keys(getComputedDisplayProperties({}))
  );
  assert.equal(loaded.state, false);
  assert.ok(ISSUE_DISPLAY_PROPERTIES_KEYS.filter((key) => key !== "state").every((key) => loaded[key] === true));
});

test("the time estimate and the logged time can be shown without loading custom fields", () => {
  const saved = { customproperty_logged: true, customproperty_effort: true, customproperty_price: true };
  assert.deepEqual(shownFieldKeys(saved, fields), [
    "customproperty_effort",
    "customproperty_logged",
    "customproperty_price",
  ]);
});

test("Team can be shown without loading custom fields", () => {
  const saved = getComputedDisplayProperties({ ...planeOn, customproperty_team: true } as never);
  assert.deepEqual(shownFieldKeys(saved, []), ["customproperty_team"]);
  assert.deepEqual(shownFieldKeys({ customproperty_team: false }, fields), []);
});
