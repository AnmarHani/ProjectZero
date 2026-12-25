/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef } from "react"; // PROJECTZERO-PATCH(W12)
import { isEqual, cloneDeep } from "lodash-es"; // PROJECTZERO-PATCH(W12)
import { observer } from "mobx-react";
import { v4 as uuidv4 } from "uuid";
// plane imports
import type { TSaveViewOptions, TUpdateViewOptions } from "@plane/constants";
import type { IWorkItemFilterInstance } from "@plane/shared-state";
import type { IIssueFilters, TWorkItemFilterExpression } from "@plane/types";
// store hooks
import { useWorkItemFilters } from "@/hooks/store/work-item-filters/use-work-item-filters";
// plane web imports
import type { TWorkItemFiltersEntityProps } from "@/hooks/work-item-filters/use-work-item-filters-config";
import { useWorkItemFiltersConfig } from "@/hooks/work-item-filters/use-work-item-filters-config";
// local imports
import type { TSharedWorkItemFiltersHOCProps, TSharedWorkItemFiltersProps } from "./shared";
// PROJECTZERO-PATCH(W12) begin
import { useUser } from "@/hooks/store/user";
import { count, isSimple } from "@/projectzero/components/condition-builder/tree";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { isFieldKey } from "@/projectzero/components/field-columns/keys";
import {
  deleteAdvancedFilter,
  getAdvancedFilter,
  setAdvancedExpression,
  upsertAdvancedFilter,
} from "@/projectzero/filters/advanced-state";
import { useFieldDisplayReady } from "@/projectzero/components/field-grouping/use-field-display"; // PROJECTZERO-PATCH(W12)
import { hasFieldCondition } from "@/projectzero/filters/visible-fields";
// PROJECTZERO-PATCH(W12) end

type TAdditionalWorkItemFiltersProps = {
  saveViewOptions?: TSaveViewOptions<TWorkItemFilterExpression>;
  updateViewOptions?: TUpdateViewOptions<TWorkItemFilterExpression>;
} & TWorkItemFiltersEntityProps;

type TWorkItemFiltersHOCProps = TSharedWorkItemFiltersHOCProps & TAdditionalWorkItemFiltersProps;

export const WorkItemFiltersHOC = observer(function WorkItemFiltersHOC(props: TWorkItemFiltersHOCProps) {
  const { children, initialWorkItemFilters } = props;

  // Only initialize filter instance when initial work item filters are defined
  if (!initialWorkItemFilters)
    return <>{typeof children === "function" ? children({ filter: undefined }) : children}</>;

  return (
    <WorkItemFilterRoot {...props} initialWorkItemFilters={initialWorkItemFilters}>
      {children}
    </WorkItemFilterRoot>
  );
});

type TWorkItemFilterProps = TSharedWorkItemFiltersProps &
  TAdditionalWorkItemFiltersProps & {
    initialWorkItemFilters: IIssueFilters;
    children: React.ReactNode | ((props: { filter: IWorkItemFilterInstance }) => React.ReactNode);
  };

const WorkItemFilterRoot = observer(function WorkItemFilterRoot(props: TWorkItemFilterProps) {
  const {
    children,
    entityType,
    entityId,
    filtersToShowByLayout,
    initialWorkItemFilters,
    isTemporary,
    saveViewOptions,
    updateFilters,
    updateViewOptions,
    showOnMount,
    ...entityConfigProps
  } = props;
  // store hooks
  const { getOrCreateFilter, deleteFilter } = useWorkItemFilters();
  const { data: currentUser } = useUser(); // PROJECTZERO-PATCH(W12)
  // derived values
  const workItemEntityID = useMemo(
    () => (isTemporary ? `TEMP-${entityId ?? uuidv4()}` : entityId),
    [isTemporary, entityId]
  );
  // memoize initial values to prevent re-computations when reference changes
  const initialUserFilters = useMemo(() => initialWorkItemFilters.richFilters, [initialWorkItemFilters]);
  // PROJECTZERO-PATCH(W12) begin
  const initialIsSimple = useMemo(() => isSimple(initialUserFilters as TConditionTree), [initialUserFilters]);
  const initialForAdapter = useMemo(
    () => (initialIsSimple ? initialUserFilters : ({} as TWorkItemFilterExpression)),
    [initialIsSimple, initialUserFilters]
  );
  const initialShowOnMount =
    showOnMount ?? (!initialIsSimple && count(initialUserFilters as TConditionTree) > 0 ? true : undefined);
  const filterIdRef = useRef<string | undefined>(undefined);
  const lastSyncedInitialRef = useRef<TConditionTree | undefined>(undefined);
  const handleExpressionChange = useCallback(
    (next: TWorkItemFilterExpression) => {
      if (filterIdRef.current) setAdvancedExpression(filterIdRef.current, next as TConditionTree);
      updateFilters?.(next);
    },
    [updateFilters]
  );
  // PROJECTZERO-PATCH(W12) end
  const workItemFiltersConfig = useWorkItemFiltersConfig({
    allowedFilters: filtersToShowByLayout ? filtersToShowByLayout : [],
    ...entityConfigProps,
  });
  // get or create filter instance
  const workItemLayoutFilter = useMemo(
    () =>
      getOrCreateFilter({
        entityType,
        entityId: workItemEntityID,
        // PROJECTZERO-PATCH(W12) begin
        initialExpression: initialForAdapter,
        onExpressionChange: handleExpressionChange,
        // PROJECTZERO-PATCH(W12) end
        expressionOptions: {
          saveViewOptions,
          updateViewOptions,
        },
        showOnMount: initialShowOnMount, // PROJECTZERO-PATCH(W12)
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [entityType, workItemEntityID, saveViewOptions, updateViewOptions, handleExpressionChange] // PROJECTZERO-PATCH(W12)
  );
  // PROJECTZERO-PATCH(W12) begin
  filterIdRef.current = workItemLayoutFilter.id;

  useLayoutEffect(() => {
    const existing = getAdvancedFilter(workItemLayoutFilter.id);
    const incoming = (initialUserFilters ?? {}) as TConditionTree;
    const incomingChanged =
      lastSyncedInitialRef.current === undefined || !isEqual(incoming, lastSyncedInitialRef.current);
    if (incomingChanged) {
      lastSyncedInitialRef.current = cloneDeep(incoming);
    }
    const nextExpression = incomingChanged || !existing ? cloneDeep(incoming) : existing.expression;
    const nextInitial = incomingChanged || !existing ? cloneDeep(incoming) : existing.initialExpression;
    upsertAdvancedFilter(workItemLayoutFilter.id, {
      expression: nextExpression,
      initialExpression: nextInitial,
      userId: currentUser?.id,
      projectId: entityConfigProps.projectId,
      workspaceSlug: entityConfigProps.workspaceSlug,
      areFieldsReady: workItemFiltersConfig.areFieldsReady,
      canClear: !workItemLayoutFilter.clearFilterOptions?.isDisabled,
      canSaveView: Boolean(saveViewOptions && !saveViewOptions.isDisabled && saveViewOptions.onViewSave),
      canUpdateView: Boolean(updateViewOptions && !updateViewOptions.isDisabled && updateViewOptions.onViewUpdate),
      saveView: saveViewOptions?.onViewSave,
      updateView: updateViewOptions?.onViewUpdate,
      updateFilters,
    });
    if (incomingChanged && !initialIsSimple && count(incoming) > 0 && showOnMount === undefined) {
      workItemLayoutFilter.toggleVisibility(true);
    }
  }, [
    workItemLayoutFilter,
    initialUserFilters,
    initialIsSimple,
    currentUser?.id,
    entityConfigProps.projectId,
    entityConfigProps.workspaceSlug,
    workItemFiltersConfig.areFieldsReady,
    saveViewOptions,
    updateViewOptions,
    updateFilters,
    showOnMount,
  ]);
  // PROJECTZERO-PATCH(W12) end

  // delete filter instance when component unmounts
  useEffect(
    () => () => {
      deleteAdvancedFilter(workItemLayoutFilter.id); // PROJECTZERO-PATCH(W12)
      deleteFilter(entityType, workItemEntityID);
    },
    [deleteFilter, entityType, workItemEntityID, workItemLayoutFilter.id] // PROJECTZERO-PATCH(W12)
  );

  useEffect(() => {
    workItemLayoutFilter.configManager.setAreConfigsReady(workItemFiltersConfig.areAllConfigsInitialized);
    workItemLayoutFilter.configManager.registerAll(workItemFiltersConfig.configs);
    // PROJECTZERO-PATCH(W12) begin
    if (workItemFiltersConfig.areFieldsReady) {
      const activeIds = new Set(workItemFiltersConfig.configs.map((config) => config.id));
      for (const [id, config] of workItemLayoutFilter.configManager.filterConfigs) {
        if (isFieldKey(id) && !activeIds.has(id) && config.isEnabled) {
          workItemLayoutFilter.configManager.updateConfigByProperty(id, { isEnabled: false });
        }
      }
    }
    // PROJECTZERO-PATCH(W12) end
  }, [
    workItemFiltersConfig.areAllConfigsInitialized,
    workItemFiltersConfig.areFieldsReady, // PROJECTZERO-PATCH(W12)
    workItemFiltersConfig.configs,
    workItemLayoutFilter.configManager,
  ]);

  // PROJECTZERO-PATCH(W12) begin
  const displayReady = useFieldDisplayReady(
    initialWorkItemFilters.displayFilters,
    workItemFiltersConfig.areFieldsReady,
    workItemLayoutFilter.id
  );
  if (!displayReady || (hasFieldCondition(initialUserFilters) && !workItemFiltersConfig.areFieldsReady)) return null;
  // PROJECTZERO-PATCH(W12) end

  return <>{typeof children === "function" ? children({ filter: workItemLayoutFilter }) : children}</>;
});
