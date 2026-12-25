/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { EViewAccess } from "@plane/types";
import type { TViewSharing } from "@plane/types";
import { canDeleteView, canUpdateViewSettings, fromView, settingsPayload, toPayload } from "./sharing";

const audience = (["person", "team", "department"] as const).map((kind) => ({ kind, id: kind + "-id", label: kind }));

test("New views are private. A saved Plane view keeps its access.", () => {
  assert.deepEqual(fromView(), { sharing: "private", audience: [] });
  assert.equal(fromView({ access: EViewAccess.PRIVATE }).sharing, "private");
  assert.equal(fromView({ access: EViewAccess.PUBLIC }).sharing, "everyone");
});

test("Switching from an audience to everyone or only me clears the audience on save", () => {
  for (const sharing of ["private", "everyone"] as const) {
    const payload = toPayload({ sharing, audience });
    assert.deepEqual(payload, { pz: { sharing, audience: [] } });
    assert.deepEqual(fromView(payload), { sharing, audience: [] });
  }
});

test("The owner sees the selected names, but only kinds and IDs go back to the server", () => {
  const pz: TViewSharing = { sharing: "audience", audience, is_mine: true, can_change: true, can_delete: true };
  const view = { access: EViewAccess.PRIVATE, pz };
  assert.deepEqual(fromView(view), { sharing: "audience", audience });
  assert.deepEqual(toPayload(fromView(view), view), {
    pz: { sharing: "audience", audience: audience.map(({ kind, id }) => ({ kind, id })) },
  });
  assert.equal(canDeleteView(view, false), true);
});

test("An empty, incomplete or unsupported audience blocks the save", () => {
  assert.equal(toPayload({ sharing: "audience", audience: [] }), null);
  assert.equal(toPayload({ sharing: "audience", audience: [{ kind: "person", label: "Missing ID" }] }), null);
  assert.equal(toPayload({ sharing: "audience", audience: [{ kind: "role", id: "other", label: "Role" }] }), null);
});

test("Another editor can change details without reading or replacing the owner's sharing choices", () => {
  for (const sharing of ["everyone", "audience"] as const) {
    const view = { pz: { sharing, audience, is_mine: false, can_change: true, can_delete: false } };
    assert.deepEqual(fromView(view), { sharing, audience: [] });
    assert.deepEqual(toPayload({ sharing: "private", audience: [] }, view), {});
    assert.equal(canDeleteView(view, true), false);
  }
});

test("Delete follows the API even if the reader has a Plane admin role", () => {
  const pz: TViewSharing = { sharing: "audience", audience: [], owner_gone: true, can_change: true, can_delete: true };
  assert.equal(canDeleteView({ pz }, false), true);
  assert.equal(canDeleteView({ pz: { ...pz, can_change: false } }, true), false);
  assert.equal(canDeleteView({ access: EViewAccess.PRIVATE }, false), false);
});

test("An editor can rename or share a limited view without replacing any saved settings", () => {
  const pz: TViewSharing = {
    sharing: "everyone",
    audience: [],
    is_mine: true,
    can_change: true,
    filters_limited: true,
  };
  const view = { pz };
  const form = { rich_filters: {}, display_filters: {}, display_properties: {} };
  assert.equal(canUpdateViewSettings(view, true), false);
  assert.deepEqual(settingsPayload(view, form), {});
  assert.deepEqual(toPayload({ sharing: "private", audience: [] }, view), { pz: { sharing: "private", audience: [] } });
});

test("Creating a copy keeps visible settings. Updates still require the right to edit.", () => {
  const pz: TViewSharing = { sharing: "everyone", audience: [], can_change: true };
  const form = { rich_filters: {}, display_filters: {}, display_properties: {} };
  assert.deepEqual(settingsPayload(undefined, form), form);
  assert.deepEqual(settingsPayload({ pz }, form), form);
  assert.equal(canUpdateViewSettings({ pz }, false), true);
  assert.equal(canUpdateViewSettings({ pz: { ...pz, can_change: false } }, true), false);
  assert.equal(canUpdateViewSettings({ access: EViewAccess.PRIVATE }, true), true);
});
