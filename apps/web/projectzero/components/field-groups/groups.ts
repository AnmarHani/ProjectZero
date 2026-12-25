// SPDX-License-Identifier: AGPL-3.0-only

import { ALL_ISSUES } from "@plane/constants";
import { isFileType } from "@/projectzero/fields/types";
import type { TFieldType } from "@/projectzero/fields/types";
import { isServerGroupKey } from "./due-date";

/**
 * The types that a list may group by, as the server groups them. A file or a related item is never a group,
 * and text has too many values to make one.
 */
export const GROUPED_TYPES: readonly TFieldType[] = ["dropdown", "labels", "person", "checkbox", "date", "rating"];

/** The types that a list may sort by: all but a file and a related item, whose names a reader may not open. */
export const isSortedType = (type: TFieldType) => !isFileType(type) && type !== "relation";

/** The name of the group of items without a value. A checkbox has none, since no value reads as not ticked. */
export const NONE = "None";
export const emptyGroupOf = (type: TFieldType) => (type === "checkbox" ? "False" : NONE);

type TGrouped = Record<string, string[] | Record<string, string[]> | undefined>;

/**
 * The groups that hold an item now, in a list grouped by a custom field. An item does not carry the values of its
 * fields, so the list itself is the only place that knows them: an item stays where the server put it, and an item
 * that is in no group yet, such as a new one, goes to the group of no value until the list is read again.
 */
export function fieldGroupsHolding(
  grouped: TGrouped | undefined,
  issueId: string | undefined,
  level: "group" | "sub",
  emptyGroup: string = NONE
): string[] {
  const found = new Set<string>();
  const entries = Object.entries(grouped ?? {}).filter(([key]) => key !== ALL_ISSUES);
  const isSubGrouped = entries.some(([, ids]) => ids !== undefined && !Array.isArray(ids));
  // A sub-group that the server did not make: there is no level to put the item in.
  if (level === "sub" && !isSubGrouped) return [];
  for (const [group, ids] of entries) {
    if (!ids) continue;
    if (Array.isArray(ids)) {
      if (issueId && ids.includes(issueId)) found.add(group);
      continue;
    }
    for (const [subGroup, subIds] of Object.entries(ids)) {
      if (issueId && subIds?.includes(issueId)) found.add(level === "group" ? group : subGroup);
    }
  }
  return found.size > 0 ? [...found] : [emptyGroup];
}

/**
 * What the store groups an item by in a list grouped by a custom field: "id", since `fieldGroupsHolding` finds its
 * groups, or nothing when the server sent the list without that level, as it does for a field that the reader may not
 * see.
 */
export function fieldGroupKey(grouped: TGrouped | undefined, level: "group" | "sub"): "id" | undefined {
  if (level === "group") return Array.isArray(grouped?.[ALL_ISSUES]) ? undefined : "id";
  const isSubGrouped = Object.entries(grouped ?? {}).some(
    ([key, ids]) => key !== ALL_ISSUES && ids !== undefined && !Array.isArray(ids)
  );
  return isSubGrouped ? "id" : undefined;
}

/**
 * The group of no value of each field that a list is grouped by now, kept by the headings of the list, which know the
 * type of the field. Without it a new item goes to "None".
 */
const emptyGroups = new Map<string, string>();
export const keepEmptyGroup = (key: string, type: TFieldType) => emptyGroups.set(key, emptyGroupOf(type));
export const emptyGroupOfKey = (key: string) => emptyGroups.get(key) ?? NONE;

/** What the server reads for the next page of one group: `<groupBy>:<group>`. */
export const groupParam = (groupBy: string | null | undefined, groupId: string): string | undefined =>
  groupBy && isServerGroupKey(groupBy) && groupId !== ALL_ISSUES ? `${groupBy}:${groupId}` : undefined;

/**
 * The groups that the server returned, in the order in which a list shows them: values that have an order by that
 * order, a person by name, and the group of no value last.
 */
export function orderedGroups(keys: string[], type: TFieldType, nameOf: (id: string) => string = (id) => id): string[] {
  const held = keys.filter((key) => key !== NONE && key !== ALL_ISSUES);
  if (type === "rating") held.sort((a, b) => Number(a) - Number(b));
  else if (type === "person") held.sort((a, b) => nameOf(a).localeCompare(nameOf(b)));
  else held.sort();
  return [...held, NONE];
}
