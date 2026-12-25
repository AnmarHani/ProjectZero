// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { ILayoutDisplayFiltersOptions } from "@plane/types";
import { allowedControls, choices, copySettings, displayOptions, narrowProject } from "./controls";

const options: ILayoutDisplayFiltersOptions = {
  display_properties: ["key"],
  display_filters: { group_by: ["priority"], order_by: ["-created_at"] },
  extra_options: { access: true, values: [] },
};
test("Built-in layouts stay fully adjustable while saved layouts start fixed", () => {
  assert.equal(allowedControls().size, choices.length);
  assert.equal(displayOptions(options, allowedControls({ display_filters: { layout: "kanban" } })), undefined);
});
test("Exposing ordering and layout leaves grouping, fields, and filters fixed", () => {
  const display_filters = { layout: "list", pz_controls: ["ordering", "layout", "unknown"] };
  const allowed = allowedControls({ display_filters });
  assert.deepEqual([...allowed], ["layout", "ordering"]);
  assert.deepEqual(displayOptions(options, allowed), {
    display_properties: [],
    display_filters: { order_by: ["-created_at"] },
    extra_options: { access: false, values: [] },
  });
  assert.deepEqual(options.display_filters.group_by, ["priority"]);
});
test("A private copy has only the current settings and never copies a grant or link", () => {
  const source = {
    id: "original",
    name: "A",
    pz: { sharing: "everyone" },
    anchor: "url",
    display_filters: { layout: "list" },
    rich_filters: {},
    display_properties: {},
  };
  const result = copySettings(source, {
    richFilters: {},
    displayFilters: { layout: "calendar" },
    displayProperties: { key: true },
    kanbanFilters: undefined,
  });
  assert.deepEqual(result, {
    rich_filters: {},
    display_filters: { layout: "calendar", pz_controls: [] },
    display_properties: { key: true },
  });
});
test("A project selection narrows every branch of the creator's filter", () => {
  const original = { priority__in: "high" };
  assert.deepEqual(narrowProject(original, "x"), { and: [original, { project_id__in: "x" }] });
  assert.deepEqual(narrowProject(original, null), original);
  assert.deepEqual(narrowProject({}, "x"), { project_id__in: "x" });
});
test("The private copy keeps the current project and edited filters together", () => {
  const richFilters = { priority__in: "urgent" };
  const live = { richFilters, displayFilters: { layout: "list" }, displayProperties: {}, kanbanFilters: undefined };
  const source = { display_filters: { layout: "list" }, rich_filters: { priority__in: "low" }, display_properties: {} };
  assert.deepEqual(copySettings(source, live, "one").rich_filters, { and: [richFilters, { project_id__in: "one" }] });
  assert.deepEqual(copySettings(source, live, "two").rich_filters, { and: [richFilters, { project_id__in: "two" }] });
  assert.deepEqual(copySettings(source, live).rich_filters, richFilters);
});
