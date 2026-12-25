// SPDX-License-Identifier: AGPL-3.0-only

import { cloneDeep, isEqual } from "lodash-es";
import { action, observable, runInAction } from "mobx";
import type { IFilterInstance } from "@plane/shared-state";
import type { TWorkItemFilterExpression, TWorkItemFilterProperty } from "@plane/types";
import { isFieldKey } from "@/projectzero/components/field-columns/keys";
import {
  count,
  isEmptyTree,
  isSimple,
  unavailableKeys,
  withoutKeys,
} from "@/projectzero/components/condition-builder/tree";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { getVisibleFieldKeys } from "./visible-fields";

export type TAdvancedFilterEntry = {
  expression: TConditionTree;
  initialExpression: TConditionTree;
  userId?: string;
  projectId?: string;
  workspaceSlug: string;
  areFieldsReady: boolean;
  canClear: boolean;
  canSaveView: boolean;
  canUpdateView: boolean;
  isOpen: boolean;
  saveView?: (expression: TWorkItemFilterExpression) => void;
  updateView?: (expression: TWorkItemFilterExpression) => void | Promise<void>;
  updateFilters?: (expression: TWorkItemFilterExpression) => void;
};

const entries = observable.map<string, TAdvancedFilterEntry>();

/** Returns the ProjectZero filter entry for a work-item filter instance, or `undefined` for non-work-item filters. */
export const getAdvancedFilter = (filterId: string): TAdvancedFilterEntry | undefined => entries.get(filterId);

export const upsertAdvancedFilter = action(
  (filterId: string, next: Omit<TAdvancedFilterEntry, "isOpen"> & { isOpen?: boolean }) => {
    const existing = entries.get(filterId);
    entries.set(filterId, {
      ...next,
      isOpen: next.isOpen ?? existing?.isOpen ?? false,
    });
  }
);

export const setAdvancedExpression = action((filterId: string, expression: TConditionTree) => {
  const existing = entries.get(filterId);
  if (!existing) return;
  existing.expression = cloneDeep(expression);
});

export async function updateAdvancedView(filterId: string) {
  const entry = entries.get(filterId);
  if (!entry?.canUpdateView || !entry.updateView || getUnseenFieldKeys(entry).length > 0) {
    throw new Error("View settings cannot be updated");
  }
  // The draft can change while the request is in flight.
  const submitted = cloneDeep(entry.expression);
  await entry.updateView(submitted as TWorkItemFilterExpression);
  runInAction(() => {
    const current = entries.get(filterId);
    if (current) current.initialExpression = submitted;
  });
}

export const setAdvancedOpen = action((filterId: string, isOpen: boolean) => {
  const existing = entries.get(filterId);
  if (!existing) return;
  existing.isOpen = isOpen;
});

export const toggleAdvancedOpen = action((filterId: string) => {
  const existing = entries.get(filterId);
  if (!existing) return;
  existing.isOpen = !existing.isOpen;
});

export const deleteAdvancedFilter = action((filterId: string) => {
  entries.delete(filterId);
});

export const hasAdvancedChanges = (entry: TAdvancedFilterEntry): boolean =>
  !isEqual(entry.expression, entry.initialExpression);

/** Custom field keys referenced in `expression` that are not visible to the signed-in person. */
export function getUnseenFieldKeys(entry: TAdvancedFilterEntry): string[] {
  if (!entry.areFieldsReady || isEmptyTree(entry.expression)) return [];
  const allowed = getVisibleFieldKeys(entry.userId, entry.projectId);
  const allowedProps = allowed ? [...allowed].map((key) => ({ key })) : [];
  return unavailableKeys(entry.expression, allowedProps).filter(isFieldKey);
}

/** Expression with every unseen custom field condition removed (used for display count and builder input). */
export function getVisibleExpression(entry: TAdvancedFilterEntry): TConditionTree {
  const unseen = getUnseenFieldKeys(entry);
  return unseen.length > 0 ? withoutKeys(entry.expression, unseen) : entry.expression;
}

/** Number of visible conditions in the expression (never counts hidden fields). */
export const getVisibleConditionCount = (entry: TAdvancedFilterEntry): number => count(getVisibleExpression(entry));

/**
 * True when Plane's filter chips can draw the expression without losing information or showing an invalid pill.
 */
export function isChipDrawable(
  expression: TConditionTree,
  filter: Pick<IFilterInstance<TWorkItemFilterProperty, TWorkItemFilterExpression>, "configManager">,
  entry: TAdvancedFilterEntry
): boolean {
  if (!isSimple(expression)) return false;
  const visible = entry.areFieldsReady ? getVisibleExpression(entry) : expression;
  if (isEmptyTree(visible)) return true;
  if (!filter.configManager.areConfigsReady) return true;
  const configuredProps = [...filter.configManager.filterConfigs.keys()].map((key) => ({ key }));
  const missingChipConfig = unavailableKeys(visible, configuredProps).filter(isFieldKey);
  return missingChipConfig.length === 0;
}

/** Applies an expression from the Advanced panel, keeping Plane's filter instance in sync when chip-drawable. */
export function applyAdvancedExpression(
  filter: IFilterInstance<TWorkItemFilterProperty, TWorkItemFilterExpression>,
  entry: TAdvancedFilterEntry,
  next: TConditionTree
): void {
  const snapshot = cloneDeep(next);
  runInAction(() => {
    entry.expression = snapshot;
  });
  const candidate = snapshot as TWorkItemFilterExpression;
  if (isChipDrawable(snapshot, filter, entry)) {
    filter.resetExpression(candidate, false);
    return;
  }
  entry.updateFilters?.(candidate);
}
