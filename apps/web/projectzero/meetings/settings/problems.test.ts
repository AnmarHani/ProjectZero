// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import ar from "../../i18n/ar/meetings.json";
import en from "../../i18n/en/meetings.json";
import { calendlyFailure, calendlyProblem } from "./problems";

test("known calendar failures always have local English and Arabic guidance", () => {
  for (const code of [
    "token_refused",
    "scope_missing",
    "not_org_admin",
    "other_organization",
    "unreadable",
    "already_connected",
    "not_connected",
    "calendly_not_connected",
    "too_soon",
    "unreachable",
    "no_answer",
    "sync_failed",
    "unknown_event_type",
    "network",
  ]) {
    for (const personal of [true, false]) {
      const key = calendlyProblem(code, personal).slice("pz-meetings:problem.".length) as keyof typeof en.problem;
      assert.notEqual(key, "unknown");
      assert.ok(en.problem[key] && ar.problem[key]);
    }
  }
});
test("personal guidance never asks for the organization scope or echoes details from a provider", () => {
  const error = {
    code: "calendly_check_failed",
    message: "untrusted",
    details: { problem: "scope_missing", scopes: "untrusted" },
  };
  assert.equal(calendlyFailure(error, true), "pz-meetings:problem.personal_scope");
  assert.equal(calendlyFailure(error), "pz-meetings:problem.organization_scope");
  for (const texts of [en.problem, ar.problem]) {
    assert.ok(texts.organization_scope.includes("event_types:read"));
    assert.ok(!texts.personal_scope.includes("event_types:read"));
  }
  for (const value of ["unexpected secret", "__proto__", "constructor", null, undefined, { message: "untrusted" }]) {
    assert.equal(calendlyProblem(value, true), "pz-meetings:problem.unknown");
    assert.equal(calendlyFailure({ code: value, message: "untrusted" }), "pz-meetings:problem.unknown");
  }
});
