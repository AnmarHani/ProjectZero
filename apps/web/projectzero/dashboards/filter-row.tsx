// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { AddFilterOutline, CloseOutline, LockOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { isEqual } from "lodash-es";
import { ProjectZeroConditionBuilder } from "@/projectzero/components/condition-builder/root";
import { isEmptyTree, remove } from "@/projectzero/components/condition-builder/tree";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "./dashboard.service";
import { useDashboardEditor } from "./editor/context";
import type { TSource } from "./editor/spec";
import type { TDashboard, TFilterTree } from "./types";
import { useDashboardProperties } from "./use-dashboard-properties";
import { conditionChips, mergeFilterTrees } from "./visit-filters";

export type TFilterRowProps = {
  dashboard: TDashboard;
  visitFilters: TFilterTree;
  onVisitFiltersChange: (next: TFilterTree) => void;
};

/**
 * The free filters above the widgets. Viewers change them for their visit (`?f=` in the address); editors can also save
 * them for everyone.
 */
export function useFilterRow({ dashboard, visitFilters, onVisitFiltersChange }: TFilterRowProps) {
  const { t, currentLocale } = useTranslation();
  const editor = useDashboardEditor();
  const [pendingSaved, setPendingSaved] = useState<TFilterTree | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  const sources = useMemo<TSource[]>(() => {
    const found = new Set<TSource>();
    for (const card of dashboard.cards) {
      if (card.kind !== "text" && card.spec.source) found.add(card.spec.source);
    }
    return [...found];
  }, [dashboard.cards]);
  const properties = useDashboardProperties(sources);

  const activeSaved = useMemo(() => pendingSaved ?? dashboard.filters ?? {}, [pendingSaved, dashboard.filters]);
  const savedChips = useMemo(
    () => conditionChips(activeSaved, properties, currentLocale),
    [activeSaved, properties, currentLocale]
  );
  const visitChips = useMemo(
    () => conditionChips(visitFilters, properties, currentLocale),
    [visitFilters, properties, currentLocale]
  );
  const hasVisit = !isEmptyTree(visitFilters as TConditionTree);
  const hasSavedChange = pendingSaved !== null && !isEqual(pendingSaved, dashboard.filters ?? {});

  const removeFrom = (tree: TFilterTree, rootIndex: number | null): TFilterTree => {
    if (rootIndex === null) return {};
    return remove(tree as TConditionTree, [rootIndex]) as TFilterTree;
  };

  const saveForEveryone = async () => {
    setIsSaving(true);
    const before = dashboard.filters ?? {};
    try {
      const updated = await dashboardService.saveFilters(dashboard.id, mergeFilterTrees(activeSaved, visitFilters));
      setPendingSaved(null);
      onVisitFiltersChange({});
      void editor?.mutateDashboard(updated, { revalidate: false });
      editor?.rememberUndo(() => dashboardService.saveFilters(dashboard.id, before));
    } catch (refusal) {
      setToast({
        type: "error",
        title: (refusal as TPzError).message || t("pz-dashboards:filters.save_failed"),
      });
    } finally {
      setIsSaving(false);
    }
  };

  return {
    canEdit: dashboard.can_edit,
    properties,
    savedChips,
    visitChips,
    visitFilters,
    onVisitFiltersChange,
    removeSaved: (rootIndex: number | null) => setPendingSaved(removeFrom(activeSaved, rootIndex)),
    removeVisit: (rootIndex: number | null) => onVisitFiltersChange(removeFrom(visitFilters, rootIndex)),
    forgetSaved: hasSavedChange ? () => setPendingSaved(null) : undefined,
    save: dashboard.can_edit && (hasVisit || hasSavedChange) ? saveForEveryone : undefined,
    isSaving,
  };
}

type TFilterRow = ReturnType<typeof useFilterRow>;

/** Every other condition, in the builder that all lists of the app use. */
export function MoreFilters({ properties, visitFilters, visitChips, onVisitFiltersChange }: TFilterRow) {
  const { t } = useTranslation();
  return (
    <Popover>
      <PopoverTrigger
        render={
          <Button
            variant="ghost"
            size="md"
            stretch="auto"
            icon={<Icon icon={AddFilterOutline} />}
            label={t("pz-dashboards:quick.more")}
          />
        }
      />
      <PopoverContent side="bottom" align="start">
        <PopoverBody>
          <div className="flex w-[min(560px,calc(100vw-4rem))] max-w-full flex-col gap-3">
            <div className="flex min-h-7 items-center justify-between gap-2">
              <span className="text-body-xs-semibold text-primary">{t("pz-dashboards:quick.more")}</span>
              {visitChips.length > 0 && (
                <Button
                  variant="ghost"
                  size="sm"
                  stretch="auto"
                  label={t("pz-dashboards:filters.clear")}
                  onClick={() => onVisitFiltersChange({})}
                />
              )}
            </div>
            <ProjectZeroConditionBuilder
              value={visitFilters as TConditionTree}
              onChange={(next) => onVisitFiltersChange(next as TFilterTree)}
              properties={properties}
              maxDepth={3}
            />
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
}

function Chip({ label, isSaved, onRemove }: { label: string; isSaved?: boolean; onRemove?: () => void }) {
  const { t } = useTranslation();
  return (
    <span
      className={cn(
        "inline-flex h-7 max-w-80 min-w-0 items-center gap-1.5 rounded-md border px-2 text-body-xs-regular",
        isSaved ? "border-subtle bg-layer-2 text-secondary" : "border-accent-subtle bg-accent-subtle text-primary"
      )}
    >
      {isSaved && <Icon icon={LockOutline} size="sm" tint="tertiary" />}
      <bdi className="truncate">{label}</bdi>
      {onRemove && (
        <button
          type="button"
          aria-label={t("pz-dashboards:filters.remove_chip", { label })}
          onClick={onRemove}
          className="flex size-4 shrink-0 items-center justify-center rounded-sm text-tertiary outline-none hover:bg-layer-transparent-hover hover:text-primary focus-visible:ring-2 focus-visible:ring-accent-strong"
        >
          <Icon icon={CloseOutline} size="sm" />
        </button>
      )}
    </span>
  );
}

/** Each condition in words. Those with a lock are saved on the dashboard and apply to everybody. */
export function FilterChips(row: TFilterRow) {
  const { t } = useTranslation();
  if (!row.savedChips.length && !row.visitChips.length && !row.forgetSaved) return null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      {row.savedChips.map((chip) => (
        <Tooltip key={`saved-${chip.id}`} label={t("pz-dashboards:filters.saved_hint")}>
          <span className="inline-flex min-w-0">
            <Chip
              isSaved
              label={chip.label}
              onRemove={row.canEdit ? () => row.removeSaved(chip.rootIndex) : undefined}
            />
          </span>
        </Tooltip>
      ))}
      {row.visitChips.map((chip) => (
        <Chip key={`visit-${chip.id}`} label={chip.label} onRemove={() => row.removeVisit(chip.rootIndex)} />
      ))}
      {row.forgetSaved && (
        <Button
          variant="ghost"
          size="sm"
          stretch="auto"
          disabled={row.isSaving}
          label={t("common.cancel")}
          onClick={row.forgetSaved}
        />
      )}
      {row.save && (
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          loading={row.isSaving}
          label={t("pz-dashboards:filters.save_for_everyone")}
          onClick={() => void row.save?.()}
        />
      )}
    </div>
  );
}
