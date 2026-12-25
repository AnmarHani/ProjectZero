// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { AUTOMATION_ID } from "../../people/automation";
import { keepServiceAccounts } from "../../people/service-accounts";
import { askerOf } from "./asker";

const sara = { id: "sara", display_name: "Sara" };
const omar = { id: "omar", display_name: "Omar" };
const automation = { id: AUTOMATION_ID, display_name: "Automation" };

test("whoever looks after it answers for a program, and nobody else is replaced", () => {
  assert.equal(askerOf({ requester: automation, looked_after_by: omar }), omar);
  assert.equal(askerOf({ requester: sara, looked_after_by: omar }), sara);
  assert.equal(askerOf({ requester: sara, looked_after_by: null }), sara);
  assert.equal(askerOf({ requester: null, looked_after_by: null }), null);

  const nightly = { id: "nightly", display_name: "Nightly import" };
  keepServiceAccounts([{ ...nightly, avatar_url: "", first_name: "", last_name: "", is_bot: true }]);
  assert.equal(askerOf({ requester: nightly, looked_after_by: omar }), omar);
  assert.equal(askerOf({ requester: nightly, looked_after_by: null }), nightly);
});
