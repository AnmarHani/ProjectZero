// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TMe } from "@/projectzero/services/me.service";
import { managedDepartments } from "./managed";

const department = (id: string) => ({ id, code: id.toUpperCase(), name: { en: id, ar: "", label: id } });

const person = (permissions: Partial<TMe["permissions"]>): TMe => ({
  id: "sara",
  permissions: { organization: [], departments: {}, projects: {}, ...permissions },
  departments: [department("it"), department("hr")],
  settings_pages: [],
  working_days: [0, 1, 2, 3, 6],
  general_editable: false,
  members_manage: false,
});

test("the manager of one department, who belongs to another, gets only the first", () => {
  const me = person({ departments: { it: ["dept.types.manage"], hr: ["dept.requests.resolve"] } });
  assert.deepEqual(
    managedDepartments(me).map(({ id }) => id),
    ["it"]
  );
});

test("an org admin without a department role gets none", () => {
  assert.deepEqual(managedDepartments(person({ organization: ["org.access.manage"] })), []);
});

test("nobody is known yet, so there is none", () => {
  assert.deepEqual(managedDepartments(undefined), []);
});
