// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import test from "node:test";
import { projectOrder, projectRead, type TProjectLabel } from "./project-labels";

const row = (id: string, parent: string | null = null, shared = false): TProjectLabel => ({
  id,
  name: id,
  parent,
  color: "#333",
  sort_order: 1,
  workspace_id: "org",
  project_id: "site",
  from: shared ? { kind: "department", id: "it", label: "IT" } : null,
});

test("inherited labels precede the project's labels without changing local order", () => {
  const items = [row("first"), row("second"), row("inherited", null, true), row("child", "first")];
  const ordered = projectOrder(items);
  assert.deepEqual(
    ordered.map((item) => [item.id, item.parent]),
    [
      ["inherited", null],
      ["first", null],
      ["second", null],
      ["child", "first"],
    ]
  );
  assert.equal(items[0].id, "first");
});

test("a reused label is read-only even if it was part of a group, and its former children stay editable", () => {
  const shared = row("shared", "root", true);
  const child = row("local", "shared");
  const result = projectOrder([row("root"), shared, child]);
  assert.deepEqual(
    result.map((item) => item.parent),
    [null, null, null]
  );
  assert.equal(result[0].from?.label, "IT");
  assert.equal(result[2].from, null);
  assert.equal(child.parent, "shared");
  assert.equal(shared.parent, "root");
});

test("a deleted copy stays out of project settings when the client still holds a workspace row", () => {
  const { removed, shared } = projectRead([row("gone"), row("remaining")], [row("remaining"), row("new", null, true)]);
  assert.deepEqual([...removed], ["gone"]);
  assert.deepEqual([...shared.keys()], ["new"]);
});
