// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { runInAction } from "mobx";
import type { IIssueFilters, TWorkItemFilterExpression } from "@plane/types";
import { isBuiltinProperty, parseCondition } from "@/projectzero/components/condition-builder/operators";
import { childrenOf, isGroup } from "@/projectzero/components/condition-builder/tree";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { decodeVisitFilters } from "@/projectzero/dashboards/visit-filters";

function knownConditions(node: TConditionTree): boolean {
  if (isGroup(node)) {
    const children = childrenOf(node);
    return children.length > 0 && children.every(knownConditions);
  }
  const condition = parseCondition(node);
  if (!condition) return false;
  const key = condition.propertyKey;
  return (key !== "status" && isBuiltinProperty(key)) || /^customproperty_[0-9a-f-]{36}$/i.test(key);
}

/** An explicit {} means the person cleared every chip. Malformed URLs should leave the ordinary list alone. */
export function readListFilter(raw: string | null): TWorkItemFilterExpression | undefined {
  if (!raw) return;
  if (raw === "{}") return {};
  const tree = decodeVisitFilters(raw);
  return knownConditions(tree as TConditionTree) ? (tree as TWorkItemFilterExpression) : undefined;
}

// Track the actual MobX object, so a different store or a later visit cannot inherit this flag.
const visits = new WeakMap<IIssueFilters, { previous?: IIssueFilters }>();

export const isFindVisit = (entry: IIssueFilters) => visits.has(entry);

/** An ordinary settings request may finish after navigation to a linked list. Restore it only on Reset. */
export function deferVisitSettings(entry: IIssueFilters, settings: IIssueFilters): boolean {
  const visit = visits.get(entry);
  if (!visit) return false;
  visit.previous = settings;
  return true;
}

/** Only replace the entry in memory. Keep the original object for Reset and the back button. */
export function installVisit(filters: Record<string, IIssueFilters>, id: string, temporary: IIssueFilters) {
  const visit = { previous: filters[id] };
  runInAction(() => {
    filters[id] = temporary;
  });
  const installed = filters[id];
  visits.set(installed, visit);
  return (sameUser = true) =>
    runInAction(() => {
      visits.delete(installed);
      if (filters[id] !== installed) return;
      if (sameUser && visit.previous) filters[id] = visit.previous;
      else delete filters[id];
    });
}
