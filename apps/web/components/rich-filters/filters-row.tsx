/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React, { useCallback, useState } from "react";
import { observer } from "mobx-react";
import { AddFilterOutline, ArrowCollapseOutline } from "@makeplane/propel/icons";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { useTranslation } from "@plane/i18n";
import type { IFilterInstance } from "@plane/shared-state";
import type {
  TExternalFilter,
  TFilterProperty,
  TWorkItemFilterExpression,
  TWorkItemFilterProperty,
} from "@plane/types"; // PROJECTZERO-PATCH(W12)
import { EHeaderVariant, Header } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { cn } from "@plane/utils";
// local imports
import type { TAddFilterButtonProps } from "./add-filters/button";
import { AddFilterButton } from "./add-filters/button";
import { FilterItem } from "./filter-item/root";
import { ElementTransition, RowTransition } from "./transition-components";
import { RichFiltersViewControls } from "./view-controls";
// PROJECTZERO-PATCH(W12) begin
import { setToast } from "@plane/blocks/toast";
import { AdvancedChip, AdvancedFilterButton } from "@/projectzero/filters/advanced-chip";
import { AdvancedFilterPanel } from "@/projectzero/filters/advanced-panel";
import {
  applyAdvancedExpression,
  getAdvancedFilter,
  getUnseenFieldKeys,
  getVisibleConditionCount,
  getVisibleExpression,
  hasAdvancedChanges,
  isChipDrawable,
  toggleAdvancedOpen,
  updateAdvancedView,
} from "@/projectzero/filters/advanced-state";
import { isHiddenFieldCondition } from "@/projectzero/filters/field-configs";
import { UnavailableNotice } from "@/projectzero/filters/unavailable-notice";
// PROJECTZERO-PATCH(W12) end

export type TFiltersRowProps<K extends TFilterProperty, E extends TExternalFilter> = {
  buttonConfig?: TAddFilterButtonProps<K, E>["buttonConfig"];
  disabledAllOperations?: boolean;
  filter: IFilterInstance<K, E>;
  variant?: "modal" | "header";
};

export const FiltersRow = observer(function FiltersRow<K extends TFilterProperty, E extends TExternalFilter>(
  props: TFiltersRowProps<K, E>
) {
  const { buttonConfig, disabledAllOperations: disabledAllOperationsProp = false, filter, variant = "header" } = props;
  // states
  const [isUpdating, setIsUpdating] = useState(false);
  // plane hooks
  const { t } = useTranslation();
  // derived values
  const disabledAllOperations = disabledAllOperationsProp || !filter.configManager.areConfigsReady;
  // PROJECTZERO-PATCH(W12) begin
  const advanced = getAdvancedFilter(filter.id);
  const workItemFilter = advanced
    ? (filter as unknown as IFilterInstance<TWorkItemFilterProperty, TWorkItemFilterExpression>)
    : undefined;
  const unseenKeys = advanced ? getUnseenFieldKeys(advanced) : [];
  const isAdvancedMode = Boolean(
    advanced && workItemFilter && !isChipDrawable(advanced.expression, workItemFilter, advanced)
  );
  const advancedVisibleCount = advanced ? getVisibleConditionCount(advanced) : 0;
  const visibleConditions = filter.allConditionsForDisplay.filter(
    (condition) =>
      !isHiddenFieldCondition(condition.property, (property) => filter.configManager.getConfigByProperty(property as K))
  );
  const hasAnyConditions = isAdvancedMode ? advancedVisibleCount > 0 : visibleConditions.length > 0;
  const canClear = isAdvancedMode
    ? Boolean(advanced?.canClear && hasAnyConditions)
    : filter.canClearFilters && hasAnyConditions;
  const canSaveView = isAdvancedMode
    ? Boolean(advanced?.canSaveView && hasAnyConditions)
    : filter.canSaveView && hasAnyConditions;
  const canUpdateView =
    unseenKeys.length === 0 &&
    (isAdvancedMode
      ? Boolean(
          advanced?.canUpdateView && (hasAdvancedChanges(advanced) || filter.updateViewOptions?.hasAdditionalChanges)
        )
      : filter.canUpdateView);
  // PROJECTZERO-PATCH(W12) end
  const showMinimize = !disabledAllOperations && variant === "header";
  const hasAvailableOperations = !disabledAllOperations && (canClear || canSaveView || canUpdateView || showMinimize); // PROJECTZERO-PATCH(W12)

  const headerButtonConfig: Partial<TAddFilterButtonProps<K, E>["buttonConfig"]> = {
    label: null,
  };

  const modalButtonConfig: Partial<TAddFilterButtonProps<K, E>["buttonConfig"]> = {
    label: !hasAnyConditions ? t("common.filters") : null,
  };

  // PROJECTZERO-PATCH(W12) begin
  const handleClear = useCallback(() => {
    if (advanced && workItemFilter && isAdvancedMode) {
      applyAdvancedExpression(workItemFilter, advanced, {});
      return;
    }
    void filter.clearFilters();
  }, [advanced, filter, isAdvancedMode, workItemFilter]);

  const handleSave = useCallback(() => {
    if (advanced && isAdvancedMode) {
      const toSave = unseenKeys.length > 0 ? getVisibleExpression(advanced) : advanced.expression;
      advanced.saveView?.(toSave as TWorkItemFilterExpression);
      return;
    }
    void filter.saveView();
  }, [advanced, filter, isAdvancedMode, unseenKeys.length]);
  // PROJECTZERO-PATCH(W12) end

  // PROJECTZERO-PATCH(W12) begin
  const handleUpdate = useCallback(async () => {
    if (!canUpdateView) return;
    setIsUpdating(true);
    try {
      if (isAdvancedMode) await updateAdvancedView(filter.id);
      else await filter.updateView();
      setToast({ type: "success", title: t("pz-views:updated") });
    } catch {
      setToast({ type: "error", title: t("pz-views:failed") });
    } finally {
      setTimeout(() => setIsUpdating(false), 240); // To avoid flickering
    }
  }, [canUpdateView, filter, isAdvancedMode, t]);
  // PROJECTZERO-PATCH(W12) end

  const leftContent = (
    <>
      {/* PROJECTZERO-PATCH(W12) begin */}
      {isAdvancedMode && advanced ? (
        <AdvancedChip
          count={advancedVisibleCount}
          isOpen={advanced.isOpen}
          disabled={disabledAllOperations}
          onClick={() => toggleAdvancedOpen(filter.id)}
        />
      ) : (
        <>
          {visibleConditions.map((condition) => (
            <FilterItem key={condition.id} filter={filter} condition={condition} isDisabled={disabledAllOperations} />
          ))}
          <AddFilterButton
            filter={filter}
            buttonConfig={{
              label: null,
              ...(variant === "modal" ? modalButtonConfig : headerButtonConfig),
              size: "md",
              iconConfig: {
                shouldShowIcon: true,
                iconComponent: AddFilterOutline,
              },
              ...buttonConfig,
              isDisabled: disabledAllOperations,
            }}
          />
          {advanced && (
            <AdvancedFilterButton
              isOpen={advanced.isOpen}
              disabled={disabledAllOperations}
              onClick={() => toggleAdvancedOpen(filter.id)}
            />
          )}
        </>
      )}
      {/* PROJECTZERO-PATCH(W12) end */}
    </>
  );

  const rightContent = !disabledAllOperations && (
    <>
      <ElementTransition show={canClear}>
        {" "}
        {/* PROJECTZERO-PATCH(W12) */}
        <Button
          variant="ghost"
          size="md"
          stretch="auto"
          label={filter.clearFilterOptions?.label ?? t("common.clear_all")}
          onClick={handleClear} // PROJECTZERO-PATCH(W12)
        />
      </ElementTransition>
      <RichFiltersViewControls
        save={{
          enabled: canSaveView, // PROJECTZERO-PATCH(W12)
          label: filter.saveViewOptions?.label,
          onClick: handleSave, // PROJECTZERO-PATCH(W12)
        }}
        update={{
          enabled: canUpdateView, // PROJECTZERO-PATCH(W12)
          isUpdating,
          label: filter.updateViewOptions?.label,
          onClick: handleUpdate,
        }}
      />
      {showMinimize && (
        <IconButton
          variant="ghost"
          size="md"
          icon={<Icon icon={ArrowCollapseOutline} />}
          onClick={() => filter.toggleVisibility(false)}
          aria-label={t("rich_filters.view_controls.hide_filters")}
        />
      )}
    </>
  );

  const mainContent = (
    <div className="flex w-full items-start gap-2 rounded-lg bg-layer-1 px-4 py-2">
      <div className="flex w-full flex-wrap items-center gap-2">{leftContent}</div>
      <div
        className={cn("flex items-center gap-2 border-l border-subtle pl-4", {
          "border-l-transparent pl-0": !hasAvailableOperations,
        })}
      >
        {rightContent}
      </div>
    </div>
  );

  const ModalVariant = (
    <div className="flex min-h-11 w-full flex-wrap items-center gap-2 rounded-lg bg-layer-1">{mainContent}</div>
  );

  const HeaderVariant = (
    <Header variant={EHeaderVariant.TERNARY} className="min-h-11 bg-surface-1 !px-3">
      {mainContent}
    </Header>
  );

  if (!filter.configManager.areConfigsReady && !hasAnyConditions) {
    return (
      <RowTransition show={filter.isVisible}>
        <Loader>
          <Loader.Item height="44px" width="100%" className={cn({ "rounded-none": variant === "header" })} />
        </Loader>
      </RowTransition>
    );
  }

  return (
    <RowTransition show={filter.isVisible}>
      {variant === "modal" ? ModalVariant : HeaderVariant}
      {/* PROJECTZERO-PATCH(W12) begin */}
      {advanced && !advanced.isOpen && unseenKeys.length > 0 && (
        <div className="border-b border-subtle bg-layer-1 px-4 py-2">
          <UnavailableNotice />
        </div>
      )}
      {advanced && advanced.isOpen && workItemFilter && (
        <AdvancedFilterPanel filter={workItemFilter} entry={advanced} disabled={disabledAllOperations} />
      )}
      {/* PROJECTZERO-PATCH(W12) end */}
    </RowTransition>
  );
});
