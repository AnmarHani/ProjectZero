/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { storedType } from "@/projectzero/fields/types";
import type { IIssueDisplayFilterOptions, TIssueOrderByOptions } from "@plane/types";
import type { TField, TFieldType } from "@/projectzero/fields/types";
import { fieldKeyOf, isFieldKey } from "../field-columns/keys";
import { GROUPED_TYPES, isSortedType } from "../field-groups/groups";

export const groupableFields = <T extends Pick<TField, "type">>(fields: readonly T[]) =>
  fields.filter((field) => GROUPED_TYPES.includes(storedType(field) ?? field.type));

export const sortableFields = <T extends Pick<TField, "type">>(fields: readonly T[]) =>
  fields.filter(({ type }) => isSortedType(type));

const groupsItems = (display: IIssueDisplayFilterOptions) => display.layout === "list" || display.layout === "kanban";
const fieldOrderAllowed = (display: IIssueDisplayFilterOptions) =>
  display.layout !== "calendar" && display.layout !== "gantt_chart";

export function displayFieldKeys(display?: IIssueDisplayFilterOptions) {
  if (!display || !fieldOrderAllowed(display)) return [];
  const grouped = groupsItems(display);
  return [grouped && display.group_by, grouped && display.sub_group_by, display.order_by?.replace(/^-/, "")].filter(
    (key): key is string => !!key && isFieldKey(key)
  );
}

/** Re-read the active view only when a saved value can change a row's position. */
export function affectsDisplay(display: IIssueDisplayFilterOptions | undefined, changed: string[]) {
  const keys = displayFieldKeys(display);
  return changed.some((id) => keys.includes(fieldKeyOf(id)));
}

/** Leave saved preferences intact. Only this reader's query and menu use the fallback. */
export function visibleDisplay(
  display: IIssueDisplayFilterOptions | undefined,
  fields: ReadonlyMap<string, TFieldType> | undefined
) {
  if (!display) return display;
  const unavailable = (key: string | null | undefined, forSorting = false) => {
    if (!key || !isFieldKey(key)) return false;
    const type = fields?.get(key);
    return !type || !(forSorting ? fieldOrderAllowed(display) && isSortedType(type) : GROUPED_TYPES.includes(type));
  };
  const grouped = groupsItems(display);
  const group = grouped && unavailable(display.group_by);
  const sub = group || (grouped && unavailable(display.sub_group_by));
  const sort = unavailable(display.order_by?.replace(/^-/, ""), true);
  if (!sub && !sort) return display;
  return {
    ...display,
    ...(group && { group_by: null }),
    ...(sub && { sub_group_by: null }),
    ...(sort && { order_by: "-created_at" as const }),
  };
}

/** Field values load separately. Keep the server's order, including ties and empty values across pages. */
export function fieldOrderedIds(issues: { id: string }[], orderBy?: TIssueOrderByOptions) {
  return orderBy && isFieldKey(orderBy.replace(/^-/, "")) ? issues.map(({ id }) => id) : undefined;
}
