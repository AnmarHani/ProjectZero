/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { EPageAccess } from "@plane/constants";
import { EUserProjectRoles } from "@plane/types";
import { changeDocQuery, DOC_TABS, docHref, docPayload, docProjects, libraryHref, readDocQuery } from "./directory";

const query = readDocQuery(new URLSearchParams("tab=favorites&project=one&q=ملف+%26+Plan&page=3"));

test("all four Doc tabs keep the title and project while starting again on page one", () => {
  for (const tab of DOC_TABS) {
    assert.deepEqual(readDocQuery(changeDocQuery(query, { tab })), {
      tab,
      project: "one",
      q: "ملف & Plan",
      page: 1,
    });
  }
});

test("search and project changes return to page one, paging keeps the filters", () => {
  assert.deepEqual(readDocQuery(changeDocQuery(query, { q: "next" })), { ...query, q: "next", page: 1 });
  assert.deepEqual(readDocQuery(changeDocQuery(query, { project: null })), { ...query, project: null, page: 1 });
  assert.deepEqual(readDocQuery(changeDocQuery(query, { page: 4 })), { ...query, page: 4 });
  assert.equal(changeDocQuery(query, { tab: "all", q: "", project: null }).toString(), "");
});

test("invalid links fall back to the first page and never forward unknown parameters", () => {
  for (const page of ["0", "-1", "1.5", "many", "1000000001"]) {
    assert.deepEqual(readDocQuery(new URLSearchParams(`tab=other&page=${page}&owner=me`)), {
      tab: "all",
      q: "",
      project: null,
      page: 1,
    });
  }
  assert.equal(readDocQuery(new URLSearchParams({ q: "a".repeat(501) })).q.length, 500);
});

test("a directory result opens the original project doc", () => {
  assert.equal(docHref("org", { project: { id: "ops" }, id: "memo" }), "/org/projects/ops/pages/memo/");
});

test("active members and admins can create docs, guests can only open the library", () => {
  const active = { member_role: EUserProjectRoles.MEMBER, page_view: true, archived_at: null };
  const projects = {
    list: active,
    project: { ...active, member_role: EUserProjectRoles.ADMIN },
    guest: { ...active, member_role: EUserProjectRoles.GUEST },
    disabled: { ...active, page_view: false },
    archived: { ...active, archived_at: "2026-12-01" },
    inactive: { ...active, member_role: null },
    hidden: active,
  };
  const visible = Object.keys(projects).filter((id) => id !== "hidden");
  const byId = new Map(Object.entries(projects));
  const { libraries, destinations } = docProjects([...visible, "missing"], (id) => byId.get(id));
  assert.deepEqual([...libraries], ["list", "project", "guest"]);
  assert.deepEqual([...destinations], ["list", "project"]);
  assert.equal(docProjects([], (id) => byId.get(id)).destinations.size, 0);
});

test("a doc is private by default and only shared by explicit choice", () => {
  assert.deepEqual(docPayload("  خطة العمل  "), { name: "خطة العمل", access: EPageAccess.PRIVATE });
  assert.deepEqual(docPayload("Plan", "shared"), { name: "Plan", access: EPageAccess.PUBLIC });
  assert.equal(docPayload("   ", "shared"), null);
});

test("a filtered directory keeps the original library URL for its archive", () => {
  assert.equal(libraryHref("org", "ops"), "/org/projects/ops/pages/");
});
