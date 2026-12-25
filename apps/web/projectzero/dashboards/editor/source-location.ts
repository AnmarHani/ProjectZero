// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { childrenOf, groupKeyOf, isLeaf } from "@/projectzero/components/condition-builder/tree";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import type { TFilterTree } from "../types";
import { mergeFilterTrees } from "../visit-filters";
import type { TSource } from "./spec";

export const LOCATION_KEY = {
  work_items: "project_id",
  requests: "department",
  pending_approvals: "department",
  service_targets: "department",
  request_ratings: "department",
  approval_steps: "department",
  time_entries: "project_id",
  project_budgets: "project_id",
  cycle_history: "project_id",
  status_history: "project_id",
  meetings: "calendar_id",
  availability: "calendar_id",
  form_answers: "form",
} as const;

/** Only a standalone condition or a direct child of AND can restrict the whole source. */
export function splitLocation(source: TSource, filters: TFilterTree = {}): { ids: string[]; filters: TFilterTree } {
  const key = LOCATION_KEY[source];
  const tree = filters as TConditionTree;
  const parts = groupKeyOf(tree) === "and" ? childrenOf(tree) : [tree];
  for (const [index, part] of parts.entries()) {
    if (!isLeaf(part) || Object.keys(part).length !== 1) continue;
    const [lookup, value] = Object.entries(part)[0];
    if (typeof value !== "string" || ![key, `${key}__in`, `${key}__exact`].includes(lookup)) continue;
    const ids = value.split(",").map((id) => id.trim());
    if (ids.some((id) => !id || id.startsWith("@")) || (ids.length > 1 && lookup !== `${key}__in`)) continue;
    const rest = parts.filter((_, i) => i !== index);
    // Keep a nested AND inside its parent so merging the selection cannot promote its children.
    if (rest.length > 1 || (rest.length === 1 && groupKeyOf(rest[0]) === "and")) return { ids, filters: { and: rest } };
    return { ids, filters: rest[0] ?? {} };
  }
  return { ids: [], filters };
}

export function withLocation(source: TSource, ids: string[], filters: TFilterTree = {}): TFilterTree {
  if (!ids.length) return filters;
  return mergeFilterTrees({ [`${LOCATION_KEY[source]}__in`]: ids.join(",") }, filters);
}
