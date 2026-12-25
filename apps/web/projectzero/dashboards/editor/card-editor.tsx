// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { sortBy } from "lodash-es";
import useSWR, { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { useFilter } from "@makeplane/propel/components/combobox";
import { ComboboxField } from "@makeplane/propel/components/combobox-field";
import {
  Drawer,
  DrawerBody,
  DrawerFooter,
  DrawerHeader,
  DrawerHeaderActions,
  DrawerHeaderContent,
  DrawerPanel,
  DrawerTitle,
} from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { CloseOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import useSize from "@/hooks/use-window-size";
import { ProjectZeroConditionBuilder } from "@/projectzero/components/condition-builder/root";
import type { TConditionOption, TConditionTree } from "@/projectzero/components/condition-builder/types";
import { useCurrencies } from "@/projectzero/i18n/currencies";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { orgSettingsService } from "@/projectzero/services/org-settings.service";
import { displayFor } from "../chart-display";
import { dashboardService } from "../dashboard.service";
import { place } from "../grid/layout";
import { suggestedTitle } from "../question-presets";
import type { TWidgetDraft } from "../question-presets";
import { quickParams } from "../quick";
import { useQuick } from "../quick-context";
import type { TCard, TCardKind, TCardResult, TCardSpec, TDashboard, TFilterTree } from "../types";
import { useSourceFields, useSourceProperties } from "../use-dashboard-properties";
import { mergeFilterTrees } from "../visit-filters";
import { Choice, Problem, Step } from "./choice";
import type { TCardPreview } from "./context";
import { HowStep } from "./how-step";
import { QuestionStep } from "./question-step";
import { answer, questionOf, sourcesOf, withLook } from "./questions";
import type { TLook, TQuestion } from "./questions";
import { sourceKeys } from "./source-keys";
import { LOCATION_KEY, splitLocation, withLocation } from "./source-location";
import { changeKind, CUSTOM_KEY_RE, DEFAULT_CARD_SIZE, describe, emptySpec, problems, serializeSpec } from "./spec";
import type { TSource } from "./spec";
import { TextField } from "./text-field";

const PREVIEW_DELAY_MS = 500;
const PREVIEW_CARD_ID = "__preview__";
/** What a source counts, and what it leaves out, where that is not plain from its name. */
const HINTS: Partial<Record<TSource, string>> = {
  pending_approvals: "approval_hint",
  approval_steps: "approval_steps_hint",
  service_targets: "service_targets_hint",
  request_ratings: "request_ratings_hint",
  availability: "availability_hint",
  meetings: "meeting_hint",
  cycle_history: "cycle_history_hint",
  status_history: "status_history_hint",
  project_budgets: "budget_hint",
  time_entries: "time_hint",
  form_answers: "form_answers_hint",
};

type Props = {
  dashboard: TDashboard;
  /** Existing card being edited, or `null` when adding a new widget. */
  card: TCard | null;
  /** Without a kind the editor asks first what the person wants to see. */
  initialKind?: TCardKind;
  draft?: TWidgetDraft;
  visitFilters: TFilterTree;
  /** Positioned content shell below the dashboard header so the toolbar stays unobstructed. */
  container: HTMLElement | null;
  onPreview: (preview: TCardPreview | null) => void;
  onSaved: (dashboard: TDashboard, putBack: () => Promise<unknown>) => void;
  onClose: () => void;
};

/** Three questions beside the board. The widget itself, in its place, is the preview. */
export function ProjectZeroCardEditor({
  dashboard,
  card,
  initialKind,
  draft: firstDraft,
  visitFilters,
  container,
  onPreview,
  onSaved,
  onClose,
}: Props) {
  const { t, currentLocale } = useTranslation();
  const { mutate } = useSWRConfig();
  const { data: organization } = useSWR("pz-org-settings", orgSettingsService.load);
  const { contains } = useFilter();
  const currencies = useCurrencies();
  const [width] = useSize();
  const quick = useQuick();
  const bodyRef = useRef<HTMLDivElement>(null);

  const [authoredTitle, setTitle] = useState(card?.title);
  const [draft, setDraft] = useState(firstDraft);
  const [kind, setKind] = useState<TCardKind>(card && card.kind !== "group" ? card.kind : (initialKind ?? "bar"));
  // Split once on open. A new condition in More filters must stay there while the author edits it.
  const initialLocation = useMemo(() => splitLocation(card?.spec.source ?? "work_items", card?.spec.filters), [card]);
  const [locationIds, setLocationIds] = useState(initialLocation.ids);
  const [spec, setSpec] = useState<TCardSpec>(() =>
    card && card.kind !== "group"
      ? changeKind({ ...card.spec, filters: initialLocation.filters }, card.kind)
      : (draft?.spec ?? emptySpec(initialKind ?? "bar"))
  );
  const [question, setQuestion] = useState<TQuestion | null>(() =>
    card || initialKind ? questionOf(kind, spec) : null
  );
  const title = authoredTitle ?? suggestedTitle(draft, spec);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);

  const [previewResult, setPreviewResult] = useState<TCardResult | undefined>(undefined);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | undefined>(undefined);

  const isData = question !== null && kind !== "text";
  const source: TSource = spec.source ?? "work_items";

  const { fields, isLoading: fieldsLoading } = useSourceFields(source, isData);
  const filterProperties = useSourceProperties(source, isData, dashboard.is_shared);
  const locationLabel = t(`pz-dashboards:editor.locations.${source}`);
  const locations = filterProperties.find((property) => property.key === LOCATION_KEY[source])?.options ?? [];
  const unavailableLocations = locationIds
    .filter((id) => !locations.some((option) => option.id === id))
    .map((id) => ({ id, label: t("pz-dashboards:editor.unavailable_location") }));
  const availableKeys = useMemo(() => sourceKeys(source, fields, currentLocale), [source, fields, currentLocale]);
  const customDateKeysKey = useMemo(
    () => sortBy(availableKeys.dates.filter((item) => item.isCustom).map((item) => item.key)).join(","),
    [availableKeys.dates]
  );
  const tRef = useRef(t);
  tRef.current = t;

  const labelFor = useCallback(
    (key: string) => {
      const fromMeasure = availableKeys.measures.find((item) => item.key === key);
      if (fromMeasure) return fromMeasure.label;
      const fromGroup = availableKeys.groups.find((item) => item.key === key);
      if (fromGroup) return fromGroup.label;
      return "";
    },
    [availableKeys]
  );

  const serialized = useMemo(
    () => serializeSpec(kind, { ...spec, filters: withLocation(source, locationIds, spec.filters) }),
    [kind, spec, source, locationIds]
  );
  const defaultTitle = useMemo(
    () =>
      kind === "text"
        ? t("pz-dashboards:card.kind.text")
        : describe(serialized, { field: labelFor, locale: currentLocale }, currentLocale),
    [kind, serialized, labelFor, currentLocale, t]
  );

  const effectiveFilters = useMemo(
    () => mergeFilterTrees(dashboard.filters, visitFilters),
    [dashboard.filters, visitFilters]
  );
  const requestKey = useMemo(
    () => JSON.stringify({ kind, spec: serialized, filters: effectiveFilters, quick: quickParams(quick) }),
    [kind, serialized, effectiveFilters, quick]
  );

  const previewLayout = useMemo(() => {
    if (card) return card.layout;
    const size = DEFAULT_CARD_SIZE[kind];
    return place(
      dashboard.cards.map(({ id, layout }) => ({ id, ...layout })),
      size.w,
      size.h
    );
  }, [card, kind, dashboard.cards]);

  const previewCard = useMemo<TCard>(
    () => ({
      id: card?.id ?? PREVIEW_CARD_ID,
      kind,
      title: title.trim() || defaultTitle,
      spec: serialized,
      layout: previewLayout,
      version: card?.version ?? 0,
    }),
    [card?.id, card?.version, kind, title, defaultTitle, serialized, previewLayout]
  );

  const isAsked = question !== null;
  useEffect(() => {
    if (!isAsked) return;
    onPreview({
      cardId: previewCard.id,
      card: previewCard,
      result: isData ? previewResult : undefined,
      isLoading: isData && previewLoading,
      error: isData ? previewError : undefined,
    });
  }, [onPreview, previewCard, isAsked, isData, previewResult, previewLoading, previewError]);

  useEffect(() => () => onPreview(null), [onPreview]);

  const problemText = useCallback((code: string) => {
    const translate = tRef.current;
    const translated = translate(`pz-dashboards:editor.problems.${code}`);
    return translated === `pz-dashboards:editor.problems.${code}`
      ? translate("pz-dashboards:editor.problems.invalid")
      : translated;
  }, []);

  const collectErrors = useCallback(() => {
    const next: Record<string, string> = {};
    const dateKeySet = customDateKeysKey ? new Set(customDateKeysKey.split(",")) : undefined;
    const checkList = problems(kind, serialized, {
      customDateKeys: fieldsLoading ? undefined : dateKeySet,
    });
    for (const item of checkList) {
      if (!next[item.path]) next[item.path] = problemText(item.code);
    }
    if (isData && !fieldsLoading) {
      const measureSet = new Set(availableKeys.measures.map((item) => item.key));
      const groupSet = new Set(availableKeys.groups.map((item) => item.key));
      (serialized.measures ?? []).forEach((measure, index) => {
        if (measure.fn !== "count" && CUSTOM_KEY_RE.test(measure.key) && !measureSet.has(measure.key)) {
          next[`spec.measures.${index}.key`] = t("pz-dashboards:editor.problems.choose_another_field");
        }
      });
      if (
        serialized.group_by?.key &&
        CUSTOM_KEY_RE.test(serialized.group_by.key) &&
        !groupSet.has(serialized.group_by.key)
      ) {
        next["spec.group_by.key"] = t("pz-dashboards:editor.problems.choose_another_field");
      }
    }
    return next;
  }, [kind, serialized, fieldsLoading, customDateKeysKey, isData, availableKeys, problemText, t]);

  // Debounced live preview: one call per 500 ms pause after spec/kind/filter changes (never on title edits).
  useEffect(() => {
    if (!isData) {
      setPreviewLoading(false);
      setPreviewError(undefined);
      setPreviewResult(undefined);
      return;
    }
    const dateKeySet = customDateKeysKey ? new Set(customDateKeysKey.split(",")) : undefined;
    const localProblems = problems(kind, serialized, {
      customDateKeys: fieldsLoading ? undefined : dateKeySet,
    });
    if (localProblems.length > 0) {
      setPreviewResult(undefined);
      setPreviewError(problemText(localProblems[0].code));
      setPreviewLoading(false);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      const run = async () => {
        setPreviewLoading(true);
        setPreviewError(undefined);
        try {
          const body = { kind, spec: serialized, filters: effectiveFilters };
          const result = await dashboardService.preview(body, controller.signal, quick);
          if (controller.signal.aborted) return;
          setPreviewResult(result);
          setPreviewLoading(false);
        } catch (refusal: unknown) {
          if (controller.signal.aborted) return;
          setPreviewLoading(false);
          setPreviewResult(undefined);
          const err = refusal as TPzError;
          if (err.code === "invalid_card" && typeof err.details.path === "string") {
            const path = err.details.path;
            const code = typeof err.details.code === "string" ? err.details.code : "invalid";
            setErrors((before) => ({ ...before, [path]: problemText(code) }));
            setPreviewError(err.message || problemText(code));
          } else {
            setPreviewError(err.message || tRef.current("pz-dashboards:card.could_not_load"));
          }
        }
      };
      void run();
    }, PREVIEW_DELAY_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
    // The key holds everything that is sent, so typing a title never asks again.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [isData, requestKey, fieldsLoading, customDateKeysKey, problemText]);

  const focusFirstInvalid = () => {
    requestAnimationFrame(() => {
      const node = bodyRef.current?.querySelector<HTMLElement>("[data-pz-invalid='true']");
      node?.scrollIntoView({ block: "nearest" });
      node?.querySelector<HTMLElement>("button, input, textarea, [tabindex]")?.focus();
    });
  };

  const show = (next: { kind: TCardKind; spec: TCardSpec }) => {
    // The places of one source mean nothing in another.
    if (next.kind === "text" || next.spec.source !== source) setLocationIds([]);
    if (next.spec.source === "project_budgets" && source !== "project_budgets" && organization?.currency)
      next.spec.currency = organization.currency;
    setKind(next.kind);
    setSpec(next.spec);
    setErrors({});
    setFormError(undefined);
  };

  const ask = (next: TQuestion) => {
    show(answer(next, question ? spec : {}));
    setQuestion(next);
  };

  const showExample = (nextKind: TCardKind, example: TWidgetDraft) => {
    show({ kind: nextKind, spec: { ...example.spec } });
    setDraft(example);
    setQuestion(questionOf(nextKind, example.spec));
  };

  const handleSourceChange = (next: TSource) => {
    if (!question || next === source) return;
    const fresh = answer(question, { source: next });
    show(fresh.kind === kind ? fresh : { kind, spec: changeKind(fresh.spec, kind) });
  };

  const handleLook = (look: TLook) => show({ kind: look.kind, spec: withLook(look, spec) });

  const handleChange = (patch: Partial<TCardSpec>) => {
    setSpec((before) => {
      const next = { ...before, ...patch };
      if (next.display && !displayFor(kind, next)) delete next.display;
      return next;
    });
    setErrors({});
  };

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!question) return;
    setFormError(undefined);
    const nextErrors = collectErrors();
    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      focusFirstInvalid();
      return;
    }
    setIsSaving(true);
    try {
      const trimmedTitle = title.trim();
      const savedCard = card
        ? await dashboardService.updateCard(dashboard.id, card.id, {
            kind,
            title: trimmedTitle,
            spec: serialized,
          })
        : await dashboardService.addCard(dashboard.id, {
            kind,
            title: trimmedTitle,
            spec: serialized,
            layout: previewLayout,
          });
      const updatedDashboard: TDashboard = {
        ...dashboard,
        version: dashboard.version + 1,
        cards: card
          ? dashboard.cards.map((existing) => (existing.id === savedCard.id ? savedCard : existing))
          : [...dashboard.cards, savedCard],
      };
      onSaved(updatedDashboard, () =>
        card
          ? dashboardService.updateCard(dashboard.id, card.id, { kind: card.kind, title: card.title, spec: card.spec })
          : dashboardService.deleteCard(dashboard.id, savedCard.id)
      );
      void mutate((key) => Array.isArray(key) && key[0] === "pz-dashboards");
    } catch (refusal) {
      const err = refusal as TPzError;
      if (err.code === "invalid_card" && typeof err.details.path === "string") {
        const path = err.details.path;
        const code = typeof err.details.code === "string" ? err.details.code : "invalid";
        setErrors({ [path]: problemText(code) });
        setFormError(err.message || problemText(code));
        focusFirstInvalid();
      } else {
        setFormError(err.message || t("pz-dashboards:editor.save_failed"));
      }
      setIsSaving(false);
    }
  };

  const heading = card ? t("pz-dashboards:editor.edit_widget") : t("pz-dashboards:editor.add_widget");

  return (
    <Drawer
      open
      modal
      swipeDirection={currentLocale === "ar" ? "left" : "right"}
      onOpenChange={(open) => {
        if (!open && !isSaving) onClose();
      }}
    >
      {container ? (
        <DrawerPanel
          {...(width < 768 ? { variant: "overlay" as const } : { variant: "contained" as const, container })}
          side="end"
          size="sm"
          data-card-editor
          aria-label={heading}
        >
          <form onSubmit={(event) => void handleSave(event)} className="flex min-h-0 flex-1 flex-col gap-4">
            <DrawerHeader>
              <DrawerHeaderContent>
                <DrawerTitle>{heading}</DrawerTitle>
              </DrawerHeaderContent>
              <DrawerHeaderActions side="end">
                <IconButton
                  variant="ghost"
                  size="sm"
                  aria-label={t("close")}
                  disabled={isSaving}
                  icon={<Icon icon={CloseOutline} />}
                  onClick={onClose}
                />
              </DrawerHeaderActions>
            </DrawerHeader>

            <DrawerBody>
              <div ref={bodyRef} className="flex flex-col gap-5 pt-0.5 pb-2">
                <QuestionStep question={question} onQuestion={ask} onExample={showExample} />
                {question === "text" && (
                  <TextField
                    dashboard={dashboard}
                    cardId={previewCard.id}
                    visitFilters={visitFilters}
                    text={spec.text ?? ""}
                    onChange={(text) => handleChange({ text })}
                    error={errors["spec.text"] || undefined}
                  />
                )}
                {question && isData && (
                  <>
                    <Step title={t("pz-dashboards:editor.steps.of_what")}>
                      <Choice
                        label={t("pz-dashboards:editor.source")}
                        value={source}
                        options={sourcesOf(question, kind).map((id) => ({
                          id,
                          label: t(`pz-dashboards:editor.sources.${id}`),
                        }))}
                        hint={HINTS[source] && t(`pz-dashboards:editor.${HINTS[source]}`)}
                        error={errors["spec.source"]}
                        onChange={handleSourceChange}
                      />
                      {source === "project_budgets" && (
                        <ComboboxField<string, (typeof currencies)[number]>
                          size="md"
                          label={t("pz-field-settings:currency")}
                          items={currencies}
                          value={spec.currency ?? null}
                          onValueChange={(currency) => currency && handleChange({ currency })}
                          getItemValue={({ code }) => code}
                          getItemLabel={({ label }) => label}
                          filter={({ label }, query) => contains(label, query)}
                          empty={t("common.search.no_matches_found")}
                          searchLabel={t("common.search.label")}
                          error={errors["spec.currency"]}
                        />
                      )}
                      <fieldset className="min-w-0">
                        <legend className="mb-1 text-body-xs-medium text-secondary">{locationLabel}</legend>
                        <Select<TConditionOption>
                          key={source}
                          multiple
                          valueIds={locationIds}
                          getValues={() => [...locations, ...unavailableLocations]}
                          getOptionValue={(option) => option.id}
                          getOptionLabel={(option) => option.label}
                          placeholder={locationLabel}
                          onChange={(ids) => {
                            setLocationIds(ids);
                            setErrors((before) => ({ ...before, "spec.filters": "" }));
                          }}
                        >
                          <Select.Trigger variant="select-md" className="w-full min-w-0">
                            <Select.Value placeholder={t("pz-dashboards:editor.all_locations")} />
                          </Select.Trigger>
                        </Select>
                      </fieldset>
                      <fieldset className="min-w-0" data-pz-invalid={errors["spec.filters"] ? true : undefined}>
                        <legend className="mb-1 text-body-xs-medium text-secondary">
                          {t("pz-dashboards:editor.more_filters")}
                        </legend>
                        <ProjectZeroConditionBuilder
                          // Another question can bring its own conditions.
                          key={`${source}-${question}`}
                          value={(spec.filters ?? {}) as TConditionTree}
                          onChange={(filters) => handleChange({ filters })}
                          properties={filterProperties}
                          maxDepth={3}
                        />
                        <Problem text={errors["spec.filters"]} />
                      </fieldset>
                    </Step>
                    <HowStep
                      question={question}
                      kind={kind}
                      spec={spec}
                      source={source}
                      keys={availableKeys}
                      fieldsReady={!fieldsLoading}
                      errors={errors}
                      onLook={handleLook}
                      onChange={handleChange}
                    />
                  </>
                )}
                {question && (
                  <div className="border-t border-subtle pt-4">
                    <InputField
                      size="md"
                      orientation="vertical"
                      type="text"
                      maxLength={255}
                      dir="auto"
                      label={t("pz-dashboards:editor.title")}
                      placeholder={defaultTitle}
                      value={title}
                      error={errors.title || undefined}
                      onChange={(event) => {
                        setTitle(event.target.value);
                        setErrors((before) => ({ ...before, title: "" }));
                      }}
                    />
                  </div>
                )}

                {formError && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {formError}
                  </p>
                )}
              </div>
            </DrawerBody>

            <DrawerFooter>
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                disabled={isSaving}
                label={t("common.cancel")}
                onClick={onClose}
              />
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                type="submit"
                disabled={!question}
                loading={isSaving}
                label={t("pz-dashboards:editor.save")}
              />
            </DrawerFooter>
          </form>
        </DrawerPanel>
      ) : null}
    </Drawer>
  );
}
