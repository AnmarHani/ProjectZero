// SPDX-License-Identifier: AGPL-3.0-only

import { observable, runInAction } from "mobx";
import { isFieldKey } from "@/orgdesk/components/field-columns/keys";

const visibleKeys = observable.map<string, Set<string>>();

const scopeKey = (userId: string, projectId: string | undefined) => `${userId}:${projectId ?? "__org__"}`;

export const setVisibleFieldKeys = (userId: string, projectId: string | undefined, keys: Iterable<string>) => {
  runInAction(() => {
    visibleKeys.set(scopeKey(userId, projectId), new Set(keys));
  });
};

export const getVisibleFieldKeys = (
  userId: string | undefined,
  projectId: string | undefined
): ReadonlySet<string> | undefined => (userId ? visibleKeys.get(scopeKey(userId, projectId)) : undefined);

export const hasVisibleFieldKeys = (userId: string | undefined, projectId: string | undefined): boolean =>
  userId !== undefined && visibleKeys.has(scopeKey(userId, projectId));

const GROUP_KEYS = new Set(["and", "or", "not"]);

const isRecord = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value);

const fieldKeyFromConditionKey = (key: string): string | undefined => {
  const splitAt = key.lastIndexOf("__");
  if (splitAt <= 0 || splitAt === key.length - 2) return undefined;
  const property = key.slice(0, splitAt);
  return isFieldKey(property) ? property : undefined;
};

/** Whether a filter expression references any custom field key (`customproperty_*`). */
export function hasFieldCondition(expression: unknown): boolean {
  if (!isRecord(expression)) return false;
  for (const [key, value] of Object.entries(expression)) {
    const lower = key.toLowerCase();
    if (lower === "not") {
      if (hasFieldCondition(value)) return true;
    } else if (GROUP_KEYS.has(lower) && Array.isArray(value)) {
      if (value.some((child) => hasFieldCondition(child))) return true;
    } else if (fieldKeyFromConditionKey(key) !== undefined || isFieldKey(key)) {
      return true;
    }
  }
  return false;
}

function stripNode(node: unknown, allowed: ReadonlySet<string> | undefined): unknown {
  if (!isRecord(node)) return undefined;
  const keys = Object.keys(node);
  if (keys.length === 0) return undefined;

  const groupKey = keys.find((key) => GROUP_KEYS.has(key.toLowerCase()));
  if (groupKey) {
    const word = groupKey.toLowerCase();
    const raw = node[groupKey];
    if (word === "not") {
      const child = stripNode(raw, allowed);
      return child === undefined ? undefined : { [groupKey]: child };
    }
    if (!Array.isArray(raw)) return undefined;
    const children = raw.map((child) => stripNode(child, allowed)).filter((child) => child !== undefined);
    if (children.length === 0) return undefined;
    return children.length === 1 ? children[0] : { [groupKey]: children };
  }

  const kept: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(node)) {
    const fieldKey = fieldKeyFromConditionKey(key);
    if (fieldKey !== undefined && !allowed?.has(fieldKey)) continue;
    kept[key] = value;
  }
  return Object.keys(kept).length > 0 ? kept : undefined;
}

/**
 * Drops every custom field condition that is not in `allowed` (or all of them while `allowed` is not known yet),
 * matching the server's group collapsing so empty groups are never sent.
 */
export function withoutUnseenFieldFilters<T extends Record<string, unknown>>(
  expression: T | undefined,
  allowed: ReadonlySet<string> | undefined
): T {
  if (!expression || !hasFieldCondition(expression)) return (expression ?? {}) as T;
  return (stripNode(expression, allowed) ?? {}) as T;
}
