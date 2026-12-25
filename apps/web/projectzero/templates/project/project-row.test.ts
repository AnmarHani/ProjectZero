// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TUse } from "../../services/template.service";
import { projectRow, withCover } from "./project-row";

const typed = { name: true, description: true, lead: true };

test("only typed fields override generated project details, including a deliberately cleared lead or description", () => {
  const fields = { name: " Inherited ", identifier: " test ", description: "Template", project_lead: "person" };
  assert.deepEqual(projectRow(fields, { name: false, lead: false, description: false }), { identifier: "TEST" });
  assert.deepEqual(projectRow(fields, typed), {
    name: "Inherited",
    identifier: "TEST",
    description: "Template",
    lead: "person",
  });
  assert.deepEqual(projectRow({ description: "", project_lead: null }, typed), { lead: null, description: "" });
});

test("the selected icon or emoji is the only part of the logo sent", () => {
  const logo = {
    emoji: { value: "8986", url: "unused" },
    icon: { name: "checklist", color: "#113355", background_color: "#999999" },
  };
  assert.deepEqual(projectRow({ logo_props: { ...logo, in_use: "emoji" } }, typed).logo_props, {
    in_use: "emoji",
    emoji: { value: "8986" },
  });
  assert.deepEqual(projectRow({ logo_props: { ...logo, in_use: "icon" } }, typed).logo_props, {
    in_use: "icon",
    icon: { name: "checklist", color: "#113355" },
  });
  assert.equal(projectRow({}, typed).logo_props, undefined);
});

test("local covers are not sent to preview and a confirmed upload replaces a URL without changing the plan", () => {
  const explicit = { name: true, description: false, lead: false };
  for (const local of ["/static/cover.jpg", "/api/assets/v2/static/private/", "javascript:alert(1)"])
    assert.deepEqual(projectRow({ name: "Sample" }, explicit, local), { name: "Sample" });
  const cover = "https://example.org/cover.jpg";
  const row = { values: { client: "S" }, project: projectRow({ name: "Sample" }, explicit, cover) };
  const preview: TUse = { target: { kind: "list", folder: "folder" }, version: 3, rows: [row] };
  assert.deepEqual(withCover(preview, "upload"), {
    ...preview,
    rows: [{ ...row, project: { name: "Sample", cover_image_asset: "upload" } }],
  });
  assert.equal(preview.rows[0].project?.cover_image, cover);
});
