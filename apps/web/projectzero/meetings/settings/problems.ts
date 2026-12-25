// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TPzError } from "@/projectzero/services/pz-api.service";

const key = (name: string) => "pz-meetings:problem." + name;

/** Never turn an upstream problem, scope or response into text or a translation key. */
export function calendlyProblem(code: unknown, personal = false): string {
  switch (code) {
    case "token_refused":
      return key("refused");
    case "scope_missing":
      return key(personal ? "personal_scope" : "organization_scope");
    case "not_org_admin":
      return key(personal ? "personal_scope" : "admin");
    case "other_organization":
      return key("different");
    case "unreadable":
      return key("unreadable");
    case "already_connected":
      return key("taken");
    case "calendly_not_connected":
    case "not_connected":
      return key("off");
    case "too_soon":
      return key("wait");
    case "unknown_event_type":
      return key("event");
    case "network":
    case "unreachable":
      return key("connection");
    case "no_answer":
    case "sync_failed":
      return key("retry");
    default:
      return key("unknown");
  }
}

export function calendlyFailure(error: unknown, personal = false) {
  const failure = error as Partial<TPzError> | null;
  return calendlyProblem(failure?.details?.problem ?? failure?.code, personal);
}
