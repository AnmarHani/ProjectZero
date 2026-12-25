// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import { label } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "@/projectzero/styles/charts.css";
import { Board } from "./board";
import { DashboardHeader } from "./board-header";
import { dashboardService } from "./dashboard.service";
import { ProjectZeroDrillDrawerHost } from "./drill-drawer";
import { ProjectZeroCardEditor } from "./editor/card-editor";
import { DashboardEditorContext } from "./editor/context";
import type { TCardPreview, TDashboardEditorContext } from "./editor/context";
import { GroupDialog } from "./group-dialog";
import type { TWidgetDraft } from "./question-presets";
import { quickParams, readQuick, writeQuick } from "./quick";
import type { TQuick } from "./quick";
import { QuickContext } from "./quick-context";
import type { TCard, TCardKind, TDashboard, TFilterTree } from "./types";
import { addAgain, regroup } from "./undo";
import { useDashboard } from "./use-dashboards";
import { useFullScreen } from "./use-full-screen";
import { decodeVisitFilters, encodeVisitFilters, VISIT_FILTER_PARAM } from "./visit-filters";

/** One dashboard: its header, the bar with the choices of this visit, its widgets, and the editor beside them. */
export function ProjectZeroDashboardPage({
  workspaceSlug,
  dashboardId,
}: {
  workspaceSlug: string;
  dashboardId: string;
}) {
  const { t, currentLocale } = useTranslation();
  const { mutate: mutateGlobal } = useSWRConfig();
  const [searchParams, setSearchParams] = useSearchParams();
  const { data: dashboard, error, mutate } = useDashboard(dashboardId);

  const [months, setMonths] = useState<Record<string, string>>({});
  const selectMonth = useCallback(
    (cardId: string, month: string) => setMonths((previous) => ({ ...previous, [cardId]: month })),
    []
  );
  const [isEditing, setIsEditing] = useState(false);
  const editMode = !!dashboard?.can_edit && isEditing;
  const [groupEditor, setGroupEditor] = useState<{ group: TCard | null } | null>(null);
  const [editing, setEditing] = useState<{ card: TCard | null; kind?: TCardKind; draft?: TWidgetDraft } | null>(null);
  const [preview, setPreview] = useState<TCardPreview | null>(null);
  const [pendingDelete, setPendingDelete] = useState<TCard | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [shell, setShell] = useState<HTMLDivElement | null>(null);
  const [isFull, setIsFull] = useFullScreen();

  const [undo, setUndo] = useState<{ run: () => Promise<unknown> } | null>(null);
  const rememberUndo = useCallback((run: () => Promise<unknown>) => setUndo({ run }), []);
  const runUndo = useCallback(async () => {
    if (!undo) return;
    setUndo(null);
    try {
      await undo.run();
    } catch (refusal) {
      setToast({ type: "error", title: (refusal as TPzError).message || t("pz-dashboards:page.undo_failed") });
    }
    void mutate();
  }, [undo, mutate, t]);

  const visitFilters = useMemo(() => decodeVisitFilters(searchParams.get(VISIT_FILTER_PARAM)), [searchParams]);

  const quickText = JSON.stringify(quickParams(readQuick(searchParams)));
  // The address changes for other reasons too. The widgets are asked again only when a choice did.
  const quick = useMemo(() => readQuick(new URLSearchParams(JSON.parse(quickText))), [quickText]);
  const setQuick = useCallback(
    (next: TQuick) => setSearchParams((current) => writeQuick(current, next), { replace: true }),
    [setSearchParams]
  );

  const setVisitFilters = useCallback(
    (next: TFilterTree) => {
      const encoded = encodeVisitFilters(next);
      setSearchParams(
        (current) => {
          const updated = new URLSearchParams(current);
          if (encoded) updated.set(VISIT_FILTER_PARAM, encoded);
          else updated.delete(VISIT_FILTER_PARAM);
          return updated;
        },
        { replace: true }
      );
    },
    [setSearchParams]
  );

  useEffect(() => {
    setMonths({});
    setIsEditing(false);
    setGroupEditor(null);
    setEditing(null);
    setPreview(null);
    setPendingDelete(null);
    setUndo(null);
  }, [dashboardId, dashboard?.can_edit]);

  const previewTargetId = preview?.cardId;
  useEffect(() => {
    if (!previewTargetId) return;
    const frame = requestAnimationFrame(() => {
      shell?.querySelector("[data-preview='true']")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
    return () => cancelAnimationFrame(frame);
  }, [previewTargetId, shell]);

  const openAdd = useCallback((kind?: TCardKind, draft?: TWidgetDraft) => setEditing({ card: null, kind, draft }), []);
  const openEdit = useCallback((card: TCard) => setEditing({ card }), []);
  const closeEditor = useCallback(() => {
    setEditing(null);
    setPreview(null);
  }, []);

  const handleSaved = useCallback(
    (updated: TDashboard, putBack: () => Promise<unknown>) => {
      setEditing(null);
      setPreview(null);
      rememberUndo(putBack);
      // The saved card can change the source projects and publishing permission.
      void mutate(updated, { revalidate: true });
    },
    [mutate, rememberUndo]
  );

  const confirmDelete = useCallback(async () => {
    if (!dashboard || !pendingDelete) return;
    setIsDeleting(true);
    try {
      await dashboardService.deleteCard(dashboard.id, pendingDelete.id);
      rememberUndo(() => addAgain(dashboard, pendingDelete));
      // Deleting a member also changes its group on the server.
      void mutate();
      void mutateGlobal((key) => Array.isArray(key) && key[0] === "pz-dashboards");
      setPendingDelete(null);
    } catch (refusal) {
      setToast({
        type: "error",
        title: (refusal as TPzError).message || t("pz-dashboards:editor.delete_failed"),
      });
    } finally {
      setIsDeleting(false);
    }
  }, [dashboard, pendingDelete, mutate, mutateGlobal, rememberUndo, t]);

  const editorContext = useMemo<TDashboardEditorContext | null>(
    () =>
      dashboard
        ? {
            dashboard,
            mutateDashboard: mutate,
            months,
            selectMonth,
            visitFilters,
            setVisitFilters,
            openAdd,
            openEdit,
            requestDelete: setPendingDelete,
            isEditorOpen: editing !== null,
            rememberUndo,
            undo: undo ? () => void runUndo() : null,
          }
        : null,
    [
      dashboard,
      mutate,
      months,
      selectMonth,
      visitFilters,
      setVisitFilters,
      openAdd,
      openEdit,
      editing,
      rememberUndo,
      undo,
      runUndo,
    ]
  );

  if (error?.code === "not_found") return <NotFound />;

  const deleteName = pendingDelete ? pendingDelete.title || t(`pz-dashboards:card.kind.${pendingDelete.kind}`) : "";

  const body = () => {
    if (dashboard) {
      return (
        <Board
          key={dashboard.id}
          dashboard={dashboard}
          onMutate={mutate}
          visitFilters={visitFilters}
          onVisitFiltersChange={setVisitFilters}
          quick={quick}
          onQuickChange={setQuick}
          preview={preview}
          isEditorOpen={editing !== null}
          onStartEditing={() => setIsEditing(true)}
          editMode={editMode}
          onGroup={(group) => setGroupEditor({ group })}
          onDelete={setPendingDelete}
        />
      );
    }
    if (error) return <CouldNotLoad title={t("pz-dashboards:page.could_not_load")} retry={mutate} />;
    return (
      <Loader className="pz-dashboard-cards px-page-x py-4">
        {[3, 3, 3, 3, 8, 4, 8, 4].map((span, index) => (
          // oxlint-disable-next-line react/no-array-index-key -- frames without data
          <div key={index} style={{ gridColumn: `span ${span}`, gridRow: `span ${span === 3 ? 1 : 3}` }}>
            <Loader.Item height="100%" width="100%" />
          </div>
        ))}
      </Loader>
    );
  };

  return (
    <DashboardEditorContext value={editorContext}>
      <QuickContext value={quick}>
        <PageHead title={dashboard ? label(dashboard.name, currentLocale) : t("pz-dashboards:title")} />
        {/* Nothing is mounted again when it fills the screen, so no number is asked for twice. */}
        <div className={isFull ? "fixed inset-0 z-30 flex flex-col bg-layer-1" : "contents"}>
          {isFull ? (
            <header className="flex h-12 shrink-0 items-center gap-3 border-b border-subtle bg-surface-1 px-page-x">
              <h1 className="min-w-0 flex-1 truncate text-h6-semibold text-primary">
                {dashboard && label(dashboard.name, currentLocale)}
              </h1>
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-dashboards:page.leave_full_screen")}
                onClick={() => setIsFull(false)}
              />
            </header>
          ) : (
            <AppHeader
              header={
                <DashboardHeader
                  workspaceSlug={workspaceSlug}
                  dashboard={dashboard}
                  editMode={editMode}
                  busy={!!editing}
                  onToggle={() => setIsEditing((before) => !before)}
                  onFullScreen={() => {
                    setIsEditing(false);
                    setIsFull(true);
                  }}
                />
              }
            />
          )}
          <div ref={setShell} className="relative flex min-h-0 flex-1 flex-col overflow-hidden">
            <ContentWrapper className="bg-layer-1">{body()}</ContentWrapper>
            {dashboard && editMode && groupEditor && (
              <GroupDialog
                dashboard={dashboard}
                group={groupEditor.group}
                onClose={() => setGroupEditor(null)}
                onSaved={(created) => {
                  setGroupEditor(null);
                  rememberUndo(() => regroup(dashboard, created));
                  void mutate();
                  void mutateGlobal((key) => Array.isArray(key) && key[0] === "pz-dashboards");
                }}
              />
            )}
            {dashboard && editMode && editing && (
              <ProjectZeroCardEditor
                key={editing.card?.id ?? "new"}
                dashboard={dashboard}
                card={editing.card}
                initialKind={editing.kind}
                draft={editing.draft}
                visitFilters={visitFilters}
                container={shell}
                onPreview={setPreview}
                onSaved={handleSaved}
                onClose={closeEditor}
              />
            )}
          </div>
        </div>
        <ConfirmDialog
          isOpen={pendingDelete !== null}
          isSubmitting={isDeleting}
          title={t("pz-dashboards:editor.delete_title", { name: deleteName })}
          content={t(
            pendingDelete?.kind === "group" ? "pz-dashboards:sections.keep" : "pz-dashboards:editor.delete_text"
          )}
          handleClose={() => setPendingDelete(null)}
          handleSubmit={() => void confirmDelete()}
        />
        <ProjectZeroDrillDrawerHost workspaceSlug={workspaceSlug} dashboardId={dashboardId} />
      </QuickContext>
    </DashboardEditorContext>
  );
}
