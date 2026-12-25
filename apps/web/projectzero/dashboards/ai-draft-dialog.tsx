// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useId, useRef, useState } from "react";
import { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { DeleteOutline, RefreshOutline } from "@makeplane/propel/icons";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useAppRouter } from "@/hooks/use-app-router";
import { appendDictation } from "@/projectzero/ai/dictation";
import { DictationControl } from "@/projectzero/ai/dictation-control";
import { nodeOf, projectsOf } from "@/projectzero/places/tree";
import { useAccess } from "@/projectzero/store/use-access";
import { useTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
// oxlint-disable-next-line import/no-unassigned-import -- the directory doesn't otherwise load chart styles
import "@/projectzero/styles/charts.css";
import { draftRequest, emptyBoard, saveDraft } from "./ai-draft";
import type { TDraft, TDraftWidget, TProgress } from "./ai-draft";
import type { TBuilderTarget } from "./ai-draft-button";
import { ProjectZeroDashboardCard } from "./card";
import { dashboardService } from "./dashboard.service";
import { useDashboardEditor } from "./editor/context";
import { DEFAULT_CARD_SIZE } from "./editor/spec";
import type { TCardResult } from "./types";
import { mergeFilterTrees } from "./visit-filters";

type TPreview = TDraftWidget & { id: string; result?: TCardResult; error?: string };
type TReview = Omit<TDraft, "widgets"> & { widgets: TPreview[]; prompt: string; scope: string };

type Props = {
  target: TBuilderTarget;
  heading: string;
  onClose: () => void;
  checkStatus: () => void;
};

export default function DraftDialog({ target, heading, onClose, checkStatus }: Props) {
  const { t, currentLocale } = useTranslation();
  const { tree } = useTree();
  const { mutate } = useSWRConfig();
  const router = useAppRouter();
  const { dashboard } = target;
  const editor = useDashboardEditor();
  const [prompt, setPrompt] = useState("");
  const [scope, setScope] = useState(target.project ? "project:" + target.project : "");
  const [review, setReview] = useState<TReview>();
  const [progress, setProgress] = useState<TProgress>();
  const [error, setError] = useState("");
  const [uncertain, setUncertain] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const previews = useRef<AbortController | null>(null);
  const writes = useRef<AbortController | null>(null);
  const promptHint = useId();
  const previewHeading = useRef<HTMLHeadingElement>(null);
  const promptBox = useRef<HTMLTextAreaElement>(null);
  const busy = generating || saving;
  const locked = busy || !!progress || uncertain;
  const changed = review && (review.prompt !== prompt.trim() || review.scope !== scope);
  const hasWidgets = !!review?.widgets.length;
  const ready = review?.widgets.every(({ kind, result }) => kind === "text" || (result && !result.error));
  const { can } = useAccess();
  const projects = tree
    ? projectsOf(tree)
        .filter((id) => !dashboard?.is_shared || can("project.reports.create", { project: id }))
        .map((id) => ({ id, label: nodeOf(tree, id)?.label }))
    : [];
  const missingScope =
    scope &&
    !(
      projects.some(({ id }) => scope === "project:" + id) ||
      tree?.departments.some(({ id }) => scope === "department:" + id)
    );
  const canGenerate = !locked && !!prompt.trim() && !missingScope;
  useEffect(
    () => () => {
      controller.current?.abort();
      previews.current?.abort();
      writes.current?.abort();
    },
    []
  );

  function updateWidget(id: string, changes: Partial<TPreview>) {
    setReview(
      (before) =>
        before && {
          ...before,
          widgets: before.widgets.map((w) => (w.id === id ? { ...w, ...changes } : w)),
        }
    );
  }

  async function preview(widget: TPreview, signal: AbortSignal) {
    if (widget.kind === "text") return;
    const filters = mergeFilterTrees(dashboard?.filters, editor?.visitFilters);
    try {
      const result = await dashboardService.preview({ kind: widget.kind, spec: widget.spec, filters }, signal);
      if (!signal.aborted) updateWidget(widget.id, { result, error: result.error?.message });
    } catch (refusal) {
      if (!signal.aborted)
        updateWidget(widget.id, { error: (refusal as TPzError).message || t("pz-dashboards:card.could_not_load") });
    }
  }

  async function generate() {
    if (!canGenerate) return;
    setGenerating(true);
    setError("");
    const pending = new AbortController();
    controller.current?.abort();
    controller.current = pending;
    try {
      const draft = await dashboardService.draft(draftRequest(prompt, scope, dashboard?.id), pending.signal);
      if (pending.signal.aborted) return;
      previews.current?.abort();
      previews.current = pending;
      const widgets = draft.widgets.map((widget, index) => ({ ...widget, id: "draft-" + index }));
      setReview({ ...draft, widgets, prompt: prompt.trim(), scope });
      for (const widget of widgets) void preview(widget, pending.signal);
      requestAnimationFrame(() => previewHeading.current?.focus());
    } catch (refusal) {
      if (pending.signal.aborted) return;
      const problem = refusal as TPzError;
      setError(problem.message || t("pz-dashboards:ai.generate_failed"));
      if (problem.code === "not_found") checkStatus();
      if (problem.code === "view_only" || problem.code === "not_found") void editor?.mutateDashboard();
    } finally {
      if (controller.current === pending) controller.current = null;
      if (!pending.signal.aborted) setGenerating(false);
    }
  }

  const refreshDirectory = () => mutate((key) => Array.isArray(key) && key[0] === "pz-dashboards");
  const canSave =
    !busy && !uncertain && !changed && !missingScope && hasWidgets && ready && (dashboard || review?.title.trim());
  async function save() {
    if (!review || !canSave || writes.current) return;
    const pending = new AbortController();
    writes.current = pending;
    setSaving(true);
    setError("");
    try {
      const answer = await saveDraft(dashboardService, review, currentLocale, dashboard, progress, pending.signal);
      if (pending.signal.aborted) return;
      void refreshDirectory();
      if (answer.error) {
        if (answer.error.code === "view_only" || answer.error.code === "not_found") void editor?.mutateDashboard();
        setProgress(answer);
        setError(answer.error.message || t("pz-dashboards:editor.save_failed"));
        return;
      }
      if (dashboard) {
        void editor?.mutateDashboard(answer.board);
        const known = new Set(dashboard.cards.map(({ id }) => id));
        const added = answer.board.cards.filter(({ id }) => !known.has(id));
        editor?.rememberUndo(() => Promise.all(added.map(({ id }) => dashboardService.deleteCard(dashboard.id, id))));
      } else {
        router.push(`/${target.workspaceSlug}/dashboards/${answer.board.id}/`);
      }
      onClose();
    } catch (refusal) {
      if (pending.signal.aborted) return;
      const problem = refusal as TPzError;
      if (problem.code === "network" || problem.code === "unknown") {
        setUncertain(true);
        void refreshDirectory();
        setError(t("pz-dashboards:ai.uncertain"));
      } else {
        setError(problem.message || t("pz-common:try_again"));
      }
    } finally {
      writes.current = null;
      if (!pending.signal.aborted) setSaving(false);
    }
  }

  const generateAction = (
    <Button
      variant={hasWidgets ? "secondary" : "primary"}
      size="lg"
      stretch="auto"
      icon={review ? <Icon icon={RefreshOutline} /> : undefined}
      label={t(review ? "pz-dashboards:ai.regenerate" : "pz-dashboards:ai.generate")}
      disabled={!generating && !canGenerate}
      loading={generating}
      onClick={() => void generate()}
    />
  );

  return (
    <Dialog open onOpenChange={(open) => !open && !saving && onClose()}>
      <DialogContent size={hasWidgets && !dashboard ? "xl" : "md"}>
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{heading}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex min-w-0 flex-col gap-4 pb-1">
              <label className="flex flex-col gap-1.5 text-body-xs-medium text-primary">
                {t("pz-dashboards:ai.prompt")}
                <textarea
                  ref={promptBox}
                  dir="auto"
                  rows={hasWidgets ? 2 : 4}
                  maxLength={2000}
                  aria-label={t("pz-dashboards:ai.prompt")}
                  aria-describedby={promptHint}
                  className="w-full resize-y rounded-md border border-subtle bg-surface-1 p-3 text-body-sm-regular text-primary outline-none placeholder:text-tertiary focus:border-accent-strong"
                  placeholder={t(dashboard ? "pz-dashboards:ai.widget_example" : "pz-dashboards:ai.example")}
                  value={prompt}
                  disabled={locked}
                  onChange={(event) => setPrompt(event.target.value)}
                  onKeyDown={(event) => {
                    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
                      event.preventDefault();
                      void generate();
                    }
                  }}
                />
                <span id={promptHint} className="text-body-xs-regular text-secondary">
                  {t("pz-dashboards:ai.privacy")}
                </span>
              </label>
              {!locked && (
                <DictationControl onText={(spoken) => setPrompt((draft) => appendDictation(draft, spoken, 2000))} />
              )}
              <div className="flex flex-wrap items-end gap-2">
                <div className="min-w-0 flex-1">
                  <SelectField
                    size="lg"
                    label={t("pz-dashboards:ai.scope")}
                    disabled={locked || !tree}
                    value={scope}
                    onValueChange={(next) => setScope(next ?? "")}
                    options={[
                      { value: "", label: t("pz-dashboards:ai.everywhere") },
                      ...(missingScope
                        ? [{ value: scope, label: t("pz-dashboards:editor.unavailable_location"), disabled: true }]
                        : []),
                      {
                        key: "projects",
                        label: t("pz-dashboards:ai.projects"),
                        options: projects.map(({ id, label }) => ({ value: "project:" + id, label })),
                      },
                      {
                        key: "departments",
                        label: t("pz-dashboards:ai.departments"),
                        options: (tree?.departments ?? []).map(({ id, label }) => ({
                          value: "department:" + id,
                          label,
                        })),
                      },
                    ]}
                  />
                </div>
                {hasWidgets && !progress && !uncertain && generateAction}
              </div>
              {review && (
                <>
                  <div className="flex flex-wrap items-baseline gap-x-3 border-t border-subtle pt-3">
                    <h3 ref={previewHeading} tabIndex={-1} className="text-body-sm-medium text-primary outline-none">
                      {t("pz-dashboards:ai.preview")}
                    </h3>
                    <span className="text-body-xs-regular text-secondary">{t("pz-dashboards:page.scope")}</span>
                  </div>
                  {review.warnings.length > 0 && (
                    <p role="status" className="rounded-md bg-layer-3 p-2 text-body-xs-regular text-secondary">
                      {review.warnings.join(" ")}
                    </p>
                  )}
                  {!hasWidgets && !review.warnings.length && (
                    <p role="status" className="text-body-sm-regular text-secondary">
                      {t("pz-dashboards:ai.none")}
                    </p>
                  )}
                  {hasWidgets && !dashboard && (
                    <InputField
                      size="lg"
                      orientation="vertical"
                      dir="auto"
                      maxLength={255}
                      label={t("pz-dashboards:ai.name")}
                      value={review.title}
                      disabled={locked}
                      onChange={(event) => {
                        const title = event.target.value;
                        setReview((before) => before && { ...before, title });
                      }}
                    />
                  )}
                  <div className={cn("grid min-w-0 gap-3", review.widgets.length > 1 && "md:grid-cols-2")}>
                    {review.widgets.map((widget, index) => (
                      <div key={widget.id} data-draft-widget className="min-w-0 space-y-1">
                        <div className={DEFAULT_CARD_SIZE[widget.kind].h === 2 ? "h-40" : "h-72"}>
                          <ProjectZeroDashboardCard
                            dashboard={dashboard ?? emptyBoard}
                            card={{ ...widget, version: 0, layout: { x: 0, y: 0, ...DEFAULT_CARD_SIZE[widget.kind] } }}
                            visitFilters={editor?.visitFilters}
                            preview={{
                              result: widget.result,
                              error: widget.error,
                              isLoading: widget.kind !== "text" && !widget.error && !widget.result,
                            }}
                            draftHeader={
                              <>
                                <input
                                  dir="auto"
                                  maxLength={255}
                                  aria-label={t("pz-dashboards:ai.title")}
                                  className="my-2 h-9 min-w-0 flex-1 rounded-md border border-subtle bg-transparent px-2 text-body-sm-medium text-primary focus-visible:outline-accent-strong"
                                  value={widget.title}
                                  placeholder={t(`pz-dashboards:card.kind.${widget.kind}`)}
                                  disabled={locked}
                                  onChange={(event) => updateWidget(widget.id, { title: event.target.value })}
                                />
                                {index < (progress?.saved ?? 0) ? (
                                  <span className="text-body-xs-regular text-secondary">
                                    {t("pz-dashboards:ai.saved")}
                                  </span>
                                ) : (
                                  <IconButton
                                    variant="ghost"
                                    size="lg"
                                    icon={<Icon icon={DeleteOutline} />}
                                    aria-label={t("pz-dashboards:ai.remove")}
                                    disabled={locked}
                                    onClick={() => {
                                      setReview(
                                        (before) =>
                                          before && {
                                            ...before,
                                            warnings: before.widgets.length === 1 ? [] : before.warnings,
                                            widgets: before.widgets.filter((w) => w.id !== widget.id),
                                          }
                                      );
                                      if (review.widgets.length === 1) promptBox.current?.focus();
                                      else previewHeading.current?.focus();
                                    }}
                                  />
                                )}
                              </>
                            }
                          />
                        </div>
                        {widget.error && (
                          <Button
                            variant="secondary"
                            size="sm"
                            stretch="auto"
                            label={t("common.retry")}
                            disabled={locked}
                            onClick={() => {
                              updateWidget(widget.id, { result: undefined, error: undefined });
                              if (previews.current) void preview(widget, previews.current.signal);
                            }}
                          />
                        )}
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          </DialogBody>
        </DialogMain>
        {changed && hasWidgets && (
          <p role="status" className="px-4 pb-2 text-body-xs-regular text-secondary">
            {t("pz-dashboards:ai.changed")}
          </p>
        )}
        {error && (
          <p role="alert" className="px-4 pb-2 text-body-xs-regular text-danger-primary">
            {progress && !dashboard && t("pz-dashboards:ai.partial")} {error}
          </p>
        )}
        <DialogActions>
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            disabled={saving}
            label={t(progress || uncertain ? "close" : "common.cancel")}
            onClick={onClose}
          />
          {uncertain ? (
            <Button
              variant="primary"
              size="lg"
              stretch="auto"
              label={t("pz-dashboards:ai.directory")}
              onClick={() => {
                onClose();
                router.push(`/${target.workspaceSlug}/dashboards/?tab=mine`);
              }}
            />
          ) : hasWidgets ? (
            <Button
              variant="primary"
              size="lg"
              stretch="auto"
              label={t(progress ? "common.retry" : dashboard ? "pz-dashboards:ai.append" : "pz-dashboards:ai.save")}
              disabled={!saving && !canSave}
              loading={saving}
              onClick={() => void save()}
            />
          ) : (
            generateAction
          )}
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
