// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TApprovalRow } from "../types";
import { groupsOf } from "./groups";
import type { TAbsent } from "./groups";

const OMAR = { id: "omar", display_name: "Omar", until: "2026-12-24" };
const row = (id: string, absent: TAbsent) => ({ id, pz: { assignment: { for: absent } } }) as TApprovalRow;
const ROWS = [row("a", OMAR), row("b", null), row("c", OMAR)];
const shape = (which: "waiting" | "decided", rows: TApprovalRow[]) =>
  groupsOf(which, rows).map(({ absent, rows: inside }) => [absent?.id ?? null, inside.map(({ id }) => id)]);

test("the reader's own come first, then those of each person on leave", () =>
  assert.deepEqual(shape("waiting", ROWS), [
    [null, ["b"]],
    ["omar", ["a", "c"]],
  ]));

test("what was decided stays in the order of time", () =>
  assert.deepEqual(shape("decided", ROWS), [[null, ["a", "b", "c"]]]));
