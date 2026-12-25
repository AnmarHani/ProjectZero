// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import {
  CloseOutline,
  DeleteOutline,
  DownloadOutline,
  MoreHorizontalOutline,
  SearchOutline,
} from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { copyTextToClipboard } from "@plane/utils";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { filenameFromDisposition } from "@/projectzero/dashboards/export";
import { dayAndYear } from "@/projectzero/i18n/dates";
import { formService } from "../form.service";
import { GoogleLine } from "../import/google";
import type { TAnswer, TFilters, TForm } from "../types";
import { useRefusal } from "../use-forms";
import { Single } from "./single";
import { Summary } from "./summary";
import { AnswersTable } from "./table";
import { useCount, useSummary } from "./use-answers";

const VIEWS = ["summary", "single", "table"] as const;
type TView = (typeof VIEWS)[number];

type Props = { form: TForm; onChange: (form: TForm) => void; onCount: (count: number) => void };

/** What people answered: all of them at once, one after the other, or line by line. */
export function AnswersTab({ form, onChange, onCount }: Props) {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const { mutate } = useSWRConfig();
  const summary = useSummary(form.id);
  const live = useCount(form.id);
  const [view, setView] = useState<TView>("summary");
  const [filters, setFilters] = useState<TFilters>({});
  const [at, setAt] = useState(0);
  const [page, setPage] = useState(0);
  // The field for a search keeps its own text, and begins again with every "Clear".
  const [round, setRound] = useState(0);
  const [deleting, setDeleting] = useState<TAnswer | "all" | null>(null);
  const [isGoing, setIsGoing] = useState(false);
  const isAnonymous = form.settings.anonymous;
  const count = live.data?.count ?? summary.data?.count ?? form.answers;
  const arrived = summary.data ? count - summary.data.count : 0;
  // Those of an anonymous form appear five together, so that nobody can tell when one of them came.
  const waiting = arrived + (summary.data?.waiting ?? 0);
  const fresh = !form.settings.anonymous ? arrived : arrived > 0 && waiting >= 5 ? waiting : 0;

  useEffect(() => {
    if (live.data) onCount(live.data.count);
    // oxlint-disable-next-line react/exhaustive-deps -- only a new number is news
  }, [live.data?.count]);

  const show = () => mutate((key) => Array.isArray(key) && String(key[0]).startsWith("pz-form-") && key[2] === form.id);
  const filter = (next: TFilters) => {
    setFilters(next);
    setAt(0);
    setPage(0);
  };
  const clear = () => {
    filter({});
    setRound((before) => before + 1);
  };
  const remove = async () => {
    if (!deleting) return;
    setIsGoing(true);
    try {
      if (deleting === "all") await formService.removeAnswers(form.id);
      else await formService.removeAnswer(form.id, deleting.id);
      setAt((before) => (deleting === "all" ? 0 : Math.max(0, Math.min(before, count - 2))));
      if (deleting === "all") clear();
      await show();
    } catch (error) {
      refuse(error);
    }
    setIsGoing(false);
    setDeleting(null);
  };
  const download = async (format: "csv" | "xlsx") => {
    try {
      const { blob, disposition } = await formService.exportAnswers(form.id, format, view === "summary" ? {} : filters);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = filenameFromDisposition(disposition) ?? `${form.name}.${format}`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (error) {
      refuse(error);
    }
  };

  if (summary.error && !summary.data)
    return <CouldNotLoad title={t("pz-questionnaires:sum.not_loaded")} retry={() => summary.mutate()} />;
  if (!summary.data)
    return (
      <Loader className="flex flex-col gap-4 px-page-x py-6">
        <Loader.Item height="48px" width="50%" />
        <div className="grid gap-4 xl:grid-cols-2">
          {["a", "b", "c", "d"].map((key) => (
            <Loader.Item key={key} height="220px" width="100%" />
          ))}
        </div>
      </Loader>
    );
  const fromGoogle = <GoogleLine form={form} onChange={onChange} />;
  if (!count)
    return (
      <div className="mx-auto flex size-full max-w-6xl flex-col px-page-x py-6">
        {fromGoogle}
        <Nothing form={form} />
      </div>
    );

  const { seconds, first, last, hidden } = summary.data;
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-4 px-page-x py-6">
      {fromGoogle}
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="flex min-w-fit flex-1 items-baseline gap-3 md:min-w-0">
          <p className="flex items-baseline gap-2 whitespace-nowrap">
            <span className="text-h1-semibold text-primary tabular-nums">{count}</span>
            <span className="text-body-md-regular text-secondary">{t("pz-questionnaires:sum.count", { count })}</span>
          </p>
          {fresh > 0 && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-questionnaires:sum.fresh", { count: fresh })}
              onClick={() => void show()}
            />
          )}
          {!hidden && <Facts seconds={seconds} first={first} last={last} />}
          {!hidden && form.settings.anonymous && waiting > 0 && !fresh && (
            <p className="text-body-sm-regular text-tertiary">
              {t("pz-questionnaires:sum.waiting", { count: waiting })}
            </p>
          )}
        </div>
        {!hidden && (
          <div className="flex items-center gap-2">
            <Tabs variant="contained" value={view} onValueChange={(key) => setView(key as TView)}>
              <TabsList aria-label={t("pz-questionnaires:views.label")}>
                {VIEWS.map((key) => (
                  <Tab key={key} value={key} label={t(`pz-questionnaires:views.${key}`)} />
                ))}
              </TabsList>
            </Tabs>
            <Menu>
              <MenuTrigger
                render={
                  <IconButton
                    variant="secondary"
                    size="md"
                    aria-label={t("pz-questionnaires:views.more")}
                    icon={<Icon icon={MoreHorizontalOutline} />}
                  />
                }
              />
              <MenuContent side="bottom" align="end">
                {(["xlsx", "csv"] as const).map((format) => (
                  <MenuItem
                    key={format}
                    icon={<Icon icon={DownloadOutline} />}
                    label={t(`pz-questionnaires:export.${format}`)}
                    onClick={() => void download(format)}
                  />
                ))}
                {form.can_edit && (
                  <MenuItem
                    variant="danger"
                    icon={<Icon icon={DeleteOutline} />}
                    label={t("pz-questionnaires:clear.action")}
                    onClick={() => setDeleting("all")}
                  />
                )}
              </MenuContent>
            </Menu>
          </div>
        )}
      </div>

      {hidden ? (
        <p className="rounded-lg border border-subtle bg-surface-1 p-5 text-body-md-regular text-secondary">
          {t("pz-questionnaires:sum.hidden")}
        </p>
      ) : (
        <>
          {view !== "summary" && <FilterBar key={round} form={form} filters={filters} onChange={filter} />}
          {view === "summary" && (
            <Summary
              formId={form.id}
              summary={summary.data}
              onPick={(question, value) => {
                filter({ question, value });
                setView("table");
              }}
            />
          )}
          {view === "single" && (
            <Single
              formId={form.id}
              filters={filters}
              at={at}
              onMove={setAt}
              canDelete={form.can_edit}
              onDelete={setDeleting}
            />
          )}
          {view === "table" && (
            <AnswersTable
              formId={form.id}
              items={form.draft.items}
              isAnonymous={isAnonymous}
              filters={filters}
              onClear={clear}
              page={page}
              onPage={setPage}
              onOpen={(place) => {
                setAt(place);
                setView("single");
              }}
            />
          )}
        </>
      )}
      <ConfirmDialog
        isOpen={deleting !== null}
        isSubmitting={isGoing}
        title={t(`pz-questionnaires:clear.${deleting === "all" ? "all_title" : "one_title"}`, { count })}
        content={t(`pz-questionnaires:clear.${deleting === "all" ? "all_text" : "one_text"}`)}
        handleClose={() => setDeleting(null)}
        handleSubmit={() => void remove()}
      />
    </div>
  );
}

function Facts({ seconds, first, last }: { seconds?: number | null; first?: string; last?: string }) {
  const { t } = useTranslation();
  return (
    <p className="hidden min-w-0 truncate text-body-sm-regular text-tertiary md:block">
      {first &&
        last &&
        (first === last
          ? dayAndYear(first)
          : t("pz-questionnaires:sum.days", { first: dayAndYear(first), last: dayAndYear(last) }))}
      {!!seconds &&
        `${t("pz-questionnaires:comma")}${
          seconds < 90
            ? t("pz-questionnaires:sum.seconds", { count: seconds })
            : t("pz-questionnaires:sum.minutes", { count: Math.round(seconds / 60) })
        }`}
    </p>
  );
}

type TFilterBar = { form: TForm; filters: TFilters; onChange: (filters: TFilters) => void };

function FilterBar({ form, filters, onChange }: TFilterBar) {
  const { t } = useTranslation();
  const [query, setQuery] = useState(filters.q ?? "");
  useEffect(() => {
    if (query === (filters.q ?? "")) return;
    const timer = window.setTimeout(() => onChange({ ...filters, q: query || undefined }), 350);
    return () => window.clearTimeout(timer);
  }, [query, filters, onChange]);

  const item = form.draft.items.find(({ id }) => id === filters.question);
  const { value } = filters;
  const said =
    item?.options?.find(({ id }) => id === value)?.label ??
    (value === "other"
      ? t("pz-questionnaires:answer.other")
      : value === "true" || value === "false"
        ? t(`pz-questionnaires:answer.${value === "true" ? "yes" : "no"}`)
        : (value ?? ""));
  const isPerson = item?.type === "person";
  const search = t("pz-questionnaires:table.search");
  return (
    <div className="flex flex-wrap items-center gap-2">
      <label className="flex h-8 min-w-40 flex-1 items-center gap-2 rounded-md border border-subtle bg-surface-1 px-2 focus-within:border-accent-strong sm:max-w-64">
        <SearchOutline className="size-4 shrink-0 text-tertiary" />
        <input
          type="search"
          className="min-w-0 flex-1 bg-transparent text-body-sm-regular text-primary outline-none"
          placeholder={search}
          aria-label={search}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>
      {(["from", "to"] as const).map((key) => (
        <label key={key} className="flex h-8 items-center gap-2 text-body-sm-regular text-secondary">
          {t(`pz-questionnaires:table.${key}`)}
          <input
            type="date"
            className="h-8 rounded-md border border-subtle bg-surface-1 px-2 text-body-sm-regular text-primary outline-none focus:border-accent-strong"
            value={filters[key] ?? ""}
            onChange={(event) => onChange({ ...filters, [key]: event.target.value || undefined })}
          />
        </label>
      ))}
      {item && (
        <span className="flex h-8 max-w-full items-center gap-1 rounded-md bg-accent-subtle ps-2.5 text-body-sm-regular text-primary">
          <span className="truncate">{isPerson ? item.title : `${item.title}: ${said}`}</span>
          <IconButton
            variant="ghost"
            size="sm"
            aria-label={t("pz-questionnaires:table.clear")}
            icon={<Icon icon={CloseOutline} />}
            onClick={() => onChange({ ...filters, question: undefined, value: undefined })}
          />
        </span>
      )}
    </div>
  );
}

/** Before the first answer: what is missing until one can come. */
function Nothing({ form }: { form: TForm }) {
  const { t } = useTranslation();
  const isDraft = form.state === "draft";
  const copy = async () => {
    await copyTextToClipboard(form.address);
    setToast({ type: "success", title: t("pz-questionnaires:share.copied") });
  };
  return (
    <EmptyStateDetailed
      align="center"
      assetKey="dashboard"
      assetClassName="size-40"
      title={t(`pz-questionnaires:none.${isDraft ? "draft" : "title"}`)}
      description={t(`pz-questionnaires:none.${isDraft ? "draft_text" : "text"}`)}
      actions={isDraft ? undefined : [{ label: t("pz-questionnaires:share.copy_link"), onClick: () => void copy() }]}
    />
  );
}
