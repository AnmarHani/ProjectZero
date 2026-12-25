// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { KeyedMutator } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { AddOutline, ChevronRightOutline, DeleteOutline, EditOutline, UndoOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { AiDraftButton } from "./ai-draft-button";
import { ProjectZeroDashboardCard } from "./card";
import { dashboardService } from "./dashboard.service";
import { useDashboardEditor } from "./editor/context";
import type { TCardPreview } from "./editor/context";
import { minSize } from "./editor/spec";
import { DASHBOARD_TOOLBAR } from "./extensions";
import { ProjectZeroDashboardGrid } from "./grid/grid";
import type { TGridWidget } from "./grid/layout";
import type { TQuick } from "./quick";
import { QuickBar } from "./quick-bar";
import { dashboardSections, mergeMoves } from "./sections";
import type { TCard, TCardResult, TDashboard, TFilterTree, TLayoutPlace } from "./types";
import { Updated } from "./updated";

const LAYOUT_SAVE_DELAY = 600;

/** The widgets of a dashboard below their bar, in one grid and in one more for each section. */
export function Board({
  dashboard,
  onMutate,
  visitFilters,
  onVisitFiltersChange,
  quick,
  onQuickChange,
  preview,
  isEditorOpen,
  onStartEditing,
  editMode,
  onGroup,
  onDelete,
}: {
  dashboard: TDashboard;
  onMutate: KeyedMutator<TDashboard>;
  visitFilters: TFilterTree;
  onVisitFiltersChange: (next: TFilterTree) => void;
  quick: TQuick;
  onQuickChange: (next: TQuick) => void;
  preview: TCardPreview | null;
  isEditorOpen: boolean;
  onStartEditing: () => void;
  editMode: boolean;
  onGroup: (group: TCard | null) => void;
  onDelete: (group: TCard) => void;
}) {
  const { t } = useTranslation();
  const editor = useDashboardEditor();
  const [folded, setFolded] = useState<Set<string>>(() => new Set());
  const visibleDashboard = useMemo(
    () => (editMode ? dashboard : { ...dashboard, can_edit: false }),
    [dashboard, editMode]
  );
  const [results, setResults] = useState<Record<string, TCardResult | undefined>>({});
  const onResult = useCallback(
    (id: string, result: TCardResult | undefined) =>
      setResults((before) => (before[id] === result ? before : { ...before, [id]: result })),
    []
  );

  // Track the last server-confirmed dashboard (cards + version) so failed saves roll back cleanly.
  const savedRef = useRef<TDashboard>(dashboard);
  const pendingRef = useRef<TLayoutPlace[] | null>(null);
  const inFlightRef = useRef<Promise<void> | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  if (dashboard.id !== savedRef.current.id || dashboard.version !== savedRef.current.version) {
    savedRef.current = dashboard;
  }

  useEffect(
    () => () => {
      if (timerRef.current) clearTimeout(timerRef.current);
      timerRef.current = null;
      pendingRef.current = null;
    },
    [dashboard.id]
  );

  const save = useCallback(
    async (places: TLayoutPlace[], again: () => void) => {
      const base = savedRef.current;
      try {
        const updated = await dashboardService.saveLayout(base.id, places, base.version);
        savedRef.current = updated;
        // Another move may have arrived while `saveLayout` was in flight.
        const queued = pendingRef.current as TLayoutPlace[] | null;
        if (queued) {
          const newer = new Map(queued.map(({ card, x, y, w, h }) => [card, { x, y, w, h }]));
          const merged: TDashboard = {
            ...updated,
            cards: updated.cards.map((card) => ({ ...card, layout: newer.get(card.id) ?? card.layout })),
          };
          void onMutate(merged, { revalidate: false });
        } else {
          void onMutate(updated, { revalidate: false });
        }
      } catch (refusal) {
        const err = refusal as TPzError;
        pendingRef.current = null;
        if (timerRef.current) {
          clearTimeout(timerRef.current);
          timerRef.current = null;
        }
        if (err.code === "changed_elsewhere") {
          setToast({ type: "error", title: err.message || t("pz-dashboards:layout.changed_elsewhere") });
          void onMutate();
        } else {
          void onMutate(base, { revalidate: false });
          setToast({ type: "error", title: err.message || t("pz-dashboards:layout.not_saved") });
        }
      } finally {
        inFlightRef.current = null;
        if (pendingRef.current && !timerRef.current) timerRef.current = setTimeout(again, LAYOUT_SAVE_DELAY);
      }
    },
    [onMutate, t]
  );
  const flush = useCallback(() => {
    timerRef.current = null;
    if (inFlightRef.current || !pendingRef.current) return;
    const places = pendingRef.current;
    pendingRef.current = null;
    inFlightRef.current = save(places, flush);
  }, [save]);

  /** Puts all widgets back where they were before the last move, also when that is being saved right now. */
  const placeBack = useCallback(async (before: TLayoutPlace[]) => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = null;
    pendingRef.current = null;
    await inFlightRef.current;
    savedRef.current = await dashboardService.saveLayout(savedRef.current.id, before, savedRef.current.version);
  }, []);
  const rememberUndo = editor?.rememberUndo;

  const onLayoutChange = useCallback(
    (nextWidgets: TGridWidget[]) => {
      const places: TLayoutPlace[] = nextWidgets
        .filter(({ id }) => id !== "__preview__")
        .map(({ id, x, y, w, h }) => ({ card: id, x, y, w, h }));
      const byId = new Map(places.map(({ card, x, y, w, h }) => [card, { x, y, w, h }]));
      const optimistic: TDashboard = {
        ...dashboard,
        cards: dashboard.cards.map((card) => ({ ...card, layout: byId.get(card.id) ?? card.layout })),
      };
      const before = dashboard.cards.map(({ id, layout }) => ({ card: id, ...layout }));
      rememberUndo?.(() => placeBack(before));
      // Hand the new places back immediately so widgets never jump back while saving.
      void onMutate(optimistic, { revalidate: false });
      pendingRef.current = mergeMoves(pendingRef.current, places);
      if (timerRef.current) clearTimeout(timerRef.current);
      timerRef.current = setTimeout(flush, LAYOUT_SAVE_DELAY);
    },
    [dashboard, flush, onMutate, placeBack, rememberUndo]
  );

  const isAddingPreview = preview?.cardId === "__preview__";
  const displayCards = useMemo<TCard[]>(() => {
    if (!preview) return dashboard.cards;
    if (preview.cardId === "__preview__") return [...dashboard.cards, preview.card];
    return dashboard.cards.map((card) => (card.id === preview.cardId ? preview.card : card));
  }, [dashboard.cards, preview]);

  const { ungrouped, sections } = useMemo(() => dashboardSections(displayCards), [displayCards]);

  const cardsById = useMemo(() => new Map(displayCards.map((card) => [card.id, card])), [displayCards]);
  const renderWidget = useCallback(
    (id: string) => {
      const card = cardsById.get(id);
      if (!card) return null;
      const cardPreview = preview?.cardId === id ? preview : undefined;
      return (
        <ProjectZeroDashboardCard
          dashboard={visibleDashboard}
          card={card}
          visitFilters={visitFilters}
          preview={
            cardPreview
              ? { result: cardPreview.result, isLoading: cardPreview.isLoading, error: cardPreview.error }
              : undefined
          }
          isUnsavedPreview={cardPreview && isAddingPreview}
          onResult={onResult}
        />
      );
    },
    [cardsById, visibleDashboard, visitFilters, preview, isAddingPreview, onResult]
  );

  const shown = dashboard.cards.flatMap(({ id }) => results[id] ?? []);
  const hasNotice = shown.some(({ scope_notice }) => scope_notice);
  const oldest = shown.reduce<string | undefined>(
    (found, { computed_at }) => (!found || computed_at < found ? computed_at : found),
    undefined
  );

  const renderGrid = (cards: TCard[]) =>
    cards.length > 0 && (
      <ProjectZeroDashboardGrid
        widgets={cards.map(({ id, kind, layout }) => ({ id, ...layout, min: minSize(kind) }))}
        canEdit={editMode && !isEditorOpen}
        onChange={onLayoutChange}
        renderWidget={renderWidget}
      />
    );

  return (
    <div className={cn("transition-[padding]", isEditorOpen && "md:pe-[374px]")}>
      <QuickBar
        key={String(editMode)}
        dashboard={visibleDashboard}
        visitFilters={visitFilters}
        onVisitFiltersChange={onVisitFiltersChange}
        quick={quick}
        onQuickChange={onQuickChange}
      >
        {dashboard.cards.length > 0 && <Updated dashboardId={dashboard.id} time={oldest} hasNotice={hasNotice} />}
      </QuickBar>
      <div className="flex flex-col gap-3 px-page-x py-3">
        {editMode && (
          <div className="flex flex-wrap items-center gap-2">
            {DASHBOARD_TOOLBAR.filter(({ placement }) => placement === "create").map(({ key, Item }) => (
              <Item key={key} dashboard={dashboard} />
            ))}
            <AiDraftButton dashboard={dashboard} />
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              icon={<Icon icon={AddOutline} />}
              label={t("pz-dashboards:sections.add")}
              onClick={() => onGroup(null)}
            />
            <Button
              variant="ghost"
              size="md"
              stretch="auto"
              icon={<Icon icon={UndoOutline} />}
              label={t("pz-dashboards:page.undo")}
              disabled={!editor?.undo || isEditorOpen}
              onClick={() => editor?.undo?.()}
            />
          </div>
        )}
        {!displayCards.length ? (
          <EmptyStateDetailed
            align="center"
            assetKey="dashboard"
            assetClassName="size-40"
            title={t("pz-dashboards:page.empty")}
            actions={
              dashboard.can_edit && !editMode
                ? [
                    {
                      label: t("pz-dashboards:page.edit"),
                      onClick: onStartEditing,
                      variant: "primary",
                    },
                  ]
                : undefined
            }
          />
        ) : (
          <>
            {renderGrid(ungrouped)}
            {sections.map(({ group, widgets }) => {
              const expanded = !folded.has(group.id);
              return (
                <section key={group.id} aria-label={group.title} className="flex flex-col gap-3">
                  <div className="flex items-center gap-2 border-b border-subtle py-1">
                    <h2 className="min-w-0 flex-1">
                      <button
                        type="button"
                        aria-expanded={expanded}
                        aria-controls={"section-" + group.id}
                        onClick={() =>
                          setFolded((before) => {
                            const next = new Set(before);
                            if (next.has(group.id)) next.delete(group.id);
                            else next.add(group.id);
                            return next;
                          })
                        }
                        className="flex w-full cursor-pointer items-center gap-2 rounded-sm px-1 py-2 text-start text-body-md-medium hover:bg-layer-1-hover focus-visible:ring-2 focus-visible:ring-accent-strong"
                      >
                        <ChevronRightOutline
                          aria-hidden="true"
                          className={cn("size-4 shrink-0 text-secondary", expanded ? "rotate-90" : "rtl:rotate-180")}
                        />
                        <bdi className="min-w-0 break-words">{group.title}</bdi>
                        <span className="shrink-0 rounded-sm bg-layer-3 px-1.5 text-body-xs-regular text-secondary">
                          {t("pz-dashboards:list.widgets", { count: widgets.length })}
                        </span>
                      </button>
                    </h2>
                    {editMode && (
                      <>
                        <IconButton
                          variant="ghost"
                          size="md"
                          aria-label={t("pz-dashboards:sections.change", { name: group.title })}
                          icon={<Icon icon={EditOutline} />}
                          onClick={() => onGroup(group)}
                        />
                        <IconButton
                          variant="ghost"
                          size="md"
                          aria-label={t("pz-dashboards:sections.remove", { name: group.title })}
                          icon={<Icon icon={DeleteOutline} />}
                          onClick={() => onDelete(group)}
                        />
                      </>
                    )}
                  </div>
                  <div hidden={!expanded} id={"section-" + group.id}>
                    {expanded && renderGrid(widgets)}
                    {editMode && !widgets.length && (
                      <button
                        className="w-full rounded-md border border-dashed border-subtle p-4 text-body-sm-regular text-secondary hover:bg-layer-1-hover"
                        type="button"
                        onClick={() => onGroup(group)}
                      >
                        {t("pz-dashboards:sections.empty")}
                      </button>
                    )}
                  </div>
                </section>
              );
            })}
          </>
        )}
      </div>
    </div>
  );
}
