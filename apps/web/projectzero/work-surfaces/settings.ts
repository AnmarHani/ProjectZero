// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { EIssueLayoutTypes } from "@plane/types";
import type { IIssueDisplayFilterOptions, TIssueParams, TProfileViews } from "@plane/types";
import { areSameGroupFamily } from "@/projectzero/components/field-groups/due-date";

/** Validate old browser preferences and saved views without writing back to either source. */
export function workDisplay(
  settings: IIssueDisplayFilterOptions,
  fallback: EIssueLayoutTypes
): IIssueDisplayFilterOptions {
  const layout =
    settings.layout && Object.values(EIssueLayoutTypes).includes(settings.layout) ? settings.layout : fallback;
  const group =
    settings.group_by === "state"
      ? "state_detail.group"
      : settings.group_by || (layout === EIssueLayoutTypes.KANBAN ? "priority" : null);
  const sub = settings.sub_group_by === "state" ? "state_detail.group" : settings.sub_group_by;
  return {
    ...settings,
    layout,
    order_by: settings.order_by === "sort_order" ? "-created_at" : settings.order_by,
    group_by: group,
    sub_group_by: !group || areSameGroupFamily(group, sub) ? null : (sub ?? null),
  };
}

/** Always keep scope on subsequent pages, including a single day or group. */
export function profileScope(view: TProfileViews, userId: string, viewer: string | undefined, calendar: boolean) {
  if (view === "assigned")
    return { assignees: userId, ...(calendar && viewer === userId && { exclude_meetings: "1" }) };
  if (view === "created") return { created_by: userId };
  return { subscriber: userId };
}

type Params = Partial<Record<TIssueParams, string | boolean>>;

/** A second assignee can share a task with the person whose tab is open. Keep both constraints on load more. */
export function scopedPage(params: Params, scope?: Params) {
  const page = { ...params, ...scope };
  if (scope?.assignees && params.assignees && params.assignees !== scope.assignees) {
    const group = { assignee_id__in: params.assignees };
    const filters = typeof params.filters === "string" ? JSON.parse(params.filters) : {};
    page.filters = JSON.stringify(Object.keys(filters).length ? { and: [filters, group] } : group);
  }
  return page;
}
