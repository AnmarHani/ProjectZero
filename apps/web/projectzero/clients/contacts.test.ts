// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { cleaned, contactProblem, isBlank } from "./contacts";

const empty = { name: "", role: "", email: "", phone: "", note: "" };

test("a row nobody typed in is no contact and no problem", () => {
  assert.equal(isBlank({ ...empty, note: "  " }), true);
  assert.equal(contactProblem(empty), null);
  assert.deepEqual(cleaned([empty, { ...empty, name: " Hana " }]), [{ ...empty, name: "Hana" }]);
});

test("a contact needs a name, and an address and a number that can be one", () => {
  assert.equal(contactProblem({ ...empty, role: "Buyer" }), "name");
  assert.equal(contactProblem({ ...empty, name: "Hana", email: "hana" }), "email");
  assert.equal(contactProblem({ ...empty, name: "Hana", phone: "call me" }), "phone");
  assert.equal(contactProblem({ ...empty, name: "Hana", email: "hana@x.example", phone: "+966 (11) 555-0101" }), null);
});
