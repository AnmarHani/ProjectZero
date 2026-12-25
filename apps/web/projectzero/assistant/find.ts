// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TIssuesResponse } from "@plane/types";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";

const FIRST_ROWS = 10;

/** Use the original project even after navigation. Never turn an unfamiliar address into an unscoped query. */
export function findList(workspace: string, open: string | null, tree: TConditionTree) {
  const match = open?.match(/^\/([^/]+)\/projects\/([0-9a-f-]{36})\/issues\/?(?:\?.*)?$/i);
  if (!workspace || (open !== null && match?.[1] !== workspace)) return null;
  const project = match?.[2];
  const path = project ? `/${workspace}/projects/${project}/issues/` : `/${workspace}/workspace-views/all-issues/`;
  const filters = JSON.stringify(tree);
  return {
    project,
    href: path + "?pz_filter=" + encodeURIComponent(filters),
    params: { filters, per_page: String(FIRST_ROWS), sub_issue: true },
  };
}

/** Plane returns the full count separately from the rows on this page. */
export function firstMatches({ results, total_count }: Pick<TIssuesResponse, "results" | "total_count">) {
  if (!Array.isArray(results) || !Number.isFinite(total_count)) throw new Error("Expected an ungrouped work item list");
  return { count: total_count, rows: results.slice(0, FIRST_ROWS) };
}
