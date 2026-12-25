// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TMemberRow } from "@/projectzero/services/people.service";
import { candidates, mayAssign, mayManageRole, personLabel, transferBody } from "./rules";

function row(id: string): TMemberRow {
  return {
    id: "row-" + id,
    is_active: true,
    member: { id, first_name: "", last_name: "", display_name: "Amal", email: id + "@example.test", is_bot: false },
    pz: { manager: null },
  };
}

test("a normal grant cannot create an owner and admins need owner authorization", () => {
  for (const owner of [false, true]) {
    assert.equal(mayAssign("owner", owner), false);
    assert.equal(mayAssign("admin", owner), owner);
    for (const role of [null, "reader", "manager"]) assert.ok(mayAssign(role, owner));
  }
});

test("admin equivalents are protected by their permissions and ordinary roles are unaffected", () => {
  const admin = { key: "admin", permissions: ["org.people.manage", "org.roles.manage"] };
  const other = { key: null, permissions: ["org.people.manage"] };
  const equivalent = { key: null, permissions: [...admin.permissions, "project.read"] };
  const owner = { key: "owner", permissions: [...admin.permissions, "org.admins.manage"] };
  const catalogue = [admin, other, equivalent, owner];
  assert.ok(!mayManageRole(equivalent, false, catalogue));
  assert.ok(mayManageRole(equivalent, true, catalogue));
  assert.ok(mayManageRole(other, false, catalogue));
  assert.ok(!mayManageRole(owner, true, catalogue));
  assert.ok(!mayManageRole({ ...owner, key: null }, true, catalogue));
});

test("only other active people appear, with email to tell identical names apart", () => {
  const bot = row("bot");
  bot.member.is_bot = true;
  const left = row("left");
  left.pz.deactivated_at = "2026-01-15";
  const choices = candidates(
    [row("owner"), row("b"), row("a"), bot, left, { ...row("gone"), is_active: false }],
    "owner"
  );
  assert.deepEqual(
    choices.map((c) => c.id),
    ["a", "b"]
  );
  assert.equal(personLabel(choices[0]), "Amal · a@example.test");
  assert.notEqual(personLabel(choices[0]), personLabel(choices[1]));
});

test("only explicit confirmation for the current recipient permits a single transfer", () => {
  const [first, next] = candidates([row("a"), row("b")], "owner");
  assert.equal(transferBody(first, null, ""), null);
  assert.equal(transferBody(next, first.id, ""), null);
  assert.equal(transferBody(undefined, first.id, ""), null);
  assert.equal(transferBody(first, first.id, "a".repeat(501)), null);
  assert.deepEqual(transferBody(first, first.id, "  "), { user_id: "a", confirm: true });
  assert.deepEqual(transferBody(next, next.id, "  Change of duties  "), {
    user_id: "b",
    confirm: true,
    reason: "Change of duties",
  });
});
