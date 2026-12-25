// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useRef } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { IFilterInstance } from "@plane/shared-state";
import type { TWorkItemFilterExpression, TWorkItemFilterProperty } from "@plane/types";
import { isFieldKey } from "@/projectzero/components/field-columns/keys";
import { ProjectZeroConditionBuilder } from "@/projectzero/components/condition-builder/root";
import { count, unavailableKeys, withoutKeys } from "@/projectzero/components/condition-builder/tree";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { useItemProperties } from "@/projectzero/components/condition-builder/use-item-properties";
import { applyAdvancedExpression, getUnseenFieldKeys, setAdvancedOpen } from "./advanced-state";
import type { TAdvancedFilterEntry } from "./advanced-state";
import { UnavailableNotice } from "./unavailable-notice";

const DEBOUNCE_MS = 400;

type Props = {
  filter: IFilterInstance<TWorkItemFilterProperty, TWorkItemFilterExpression>;
  entry: TAdvancedFilterEntry;
  disabled?: boolean;
};

/**
 * Expandable panel beneath Plane's filter row housing the shared `ProjectZeroConditionBuilder`.
 * Changes save through the filter row's `updateFilters` 400 ms after the last edit.
 */
export const AdvancedFilterPanel = observer(function AdvancedFilterPanel({ filter, entry, disabled }: Props) {
  const { t } = useTranslation();
  const properties = useItemProperties({ project: entry.projectId });
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fromVisibleStore = getUnseenFieldKeys(entry);
  const fromProps = entry.areFieldsReady ? unavailableKeys(entry.expression, properties).filter(isFieldKey) : [];
  const unseenKeys = [...new Set([...fromVisibleStore, ...fromProps])];
  const unseenKeysRef = useRef<string[]>(unseenKeys);
  unseenKeysRef.current = unseenKeys;
  const cleanValue = unseenKeys.length > 0 ? withoutKeys(entry.expression, unseenKeys) : entry.expression;

  const visibleCount = count(cleanValue);

  const cancelPending = useCallback(() => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  useEffect(() => cancelPending, [cancelPending]);

  const handleChange = useCallback(
    (next: TConditionTree) => {
      cancelPending();
      const hidden = unseenKeysRef.current;
      const cleaned = hidden.length > 0 ? withoutKeys(next, hidden) : next;
      timerRef.current = setTimeout(() => {
        timerRef.current = null;
        applyAdvancedExpression(filter, entry, cleaned);
      }, DEBOUNCE_MS);
    },
    [cancelPending, entry, filter]
  );

  const handleClear = useCallback(() => {
    cancelPending();
    applyAdvancedExpression(filter, entry, {});
  }, [cancelPending, entry, filter]);

  const handleSaveAsView = useCallback(() => {
    cancelPending();
    entry.saveView?.(cleanValue as TWorkItemFilterExpression);
  }, [cancelPending, cleanValue, entry]);

  return (
    <div
      role="region"
      aria-label={t("pz-filters:title")}
      className="flex max-h-[65vh] w-full shrink-0 flex-col gap-3 overflow-y-auto border-b border-subtle bg-layer-1 px-4 py-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-body-xs-semibold text-primary">{t("pz-filters:title")}</span>
        <div className="flex flex-wrap items-center gap-2">
          {!disabled && entry.canClear && visibleCount > 0 && (
            <Button variant="ghost" size="sm" stretch="auto" label={t("pz-filters:clear")} onClick={handleClear} />
          )}
          {!disabled && entry.canSaveView && visibleCount > 0 && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-filters:save_as_view")}
              onClick={handleSaveAsView}
            />
          )}
          <IconButton
            variant="ghost"
            size="sm"
            icon={<Icon icon={CloseOutline} size="sm" />}
            aria-label={t("close")}
            onClick={() => setAdvancedOpen(filter.id, false)}
          />
        </div>
      </div>

      {unseenKeys.length > 0 && <UnavailableNotice />}

      <ProjectZeroConditionBuilder
        value={cleanValue}
        onChange={handleChange}
        properties={properties}
        maxDepth={3}
        disabled={disabled}
        projectId={entry.projectId}
      />
    </div>
  );
});
