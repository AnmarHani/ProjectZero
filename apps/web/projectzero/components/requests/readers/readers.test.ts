// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TRequestReaders } from "../types";
import { linesOf } from "./readers";

const readers: TRequestReaders = {
  groups: [
    { kind: "requester", items: [{ label: "Sara", count: null, id: "s" }] },
    {
      kind: "approvers",
      items: [
        { label: "Omar", count: null, id: "o", steps: [1, 3], begun: true },
        { label: "IT leads", count: 4, steps: [2] },
      ],
    },
    { kind: "managers", items: [{ label: "Omar", count: null, id: "o" }] },
    { kind: "viewers", items: [{ label: "IT leads", count: 4 }] },
    // Two people can have the same name.
    { kind: "emergency", items: [{ label: "Sara", count: null, id: "s2", until: "2027-01-01T10:00:00Z" }] },
  ],
  admins_can_read: false,
};

test("everybody is there once, with every reason", () => {
  assert.deepEqual(
    linesOf(readers).map(({ name, reasons }) => [name, reasons.map(({ kind }) => kind)]),
    [
      ["Sara", ["requester"]],
      ["Omar", ["approvers", "managers"]],
      ["IT leads", ["approvers", "viewers"]],
      ["Sara", ["emergency"]],
    ]
  );
  assert.deepEqual(linesOf(readers)[1].reasons[0].steps, [1, 3]);
  assert.equal(linesOf(readers)[2].count, 4);
});
