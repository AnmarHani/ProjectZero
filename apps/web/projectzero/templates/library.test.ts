/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TTemplate } from "../services/template.service";
import { recipientLabel, sections } from "./library";

const t = (key: string) => key;
const mine = {
  id: "1",
  mine: true,
  kind: "project",
  owner: { id: "1", display_name: "Lee" },
  sharing: { places: [], audience: [], reach: null, state: "private" },
} as unknown as TTemplate;
const example = { ...mine, id: "2", mine: false, example: true, owner: null };
const shared = {
  ...mine,
  id: "3",
  mine: false,
  kind: "cycle" as const,
  owner: { id: "2", display_name: "Lee" },
  sharing: { ...mine.sharing, state: "shared" as const },
};

test("preserves server order per group across pages and keeps same-named owners separate", () => {
  const rows = [shared, mine, example];
  assert.deepEqual(
    sections(rows, "kind", t, "en").map((g) => g.rows.map((r) => r.id)),
    [["3"], ["1", "2"]]
  );
  assert.deepEqual(
    sections(rows, "owner", t, "en").map((g) => g.key),
    ["1", "2", "examples"]
  );
  assert.deepEqual(sections(rows, "none", t, "en")[0].rows, rows);
});
test("groups each template under its closest readable place and respects audience redaction", () => {
  const row = {
    ...shared,
    sharing: {
      ...shared.sharing,
      places: [
        { kind: "department" as const, id: "d", label: "Finance" },
        { kind: "project" as const, id: "p", label: "Payroll" },
      ],
    },
  };
  assert.deepEqual(
    sections([example, shared, row, mine], "source", t, "ar").map((g) => g.key),
    ["project/p", "shared", "mine", "examples"]
  );
  assert.equal(recipientLabel(row.sharing), null);
  assert.deepEqual(recipientLabel({ ...row.sharing, reach: { everyone: false, places: 2, people: 0 } }), {
    name: "Finance",
    others: 1,
  });
});
