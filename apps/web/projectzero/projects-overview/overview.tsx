// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useParams, useSearchParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { ArrowDownOutline, ArrowUpOutline, SearchOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TOverviewView, TProjectRow, TProjectsOverview } from "@/projectzero/services/projects-overview.service";
import { BudgetCell, ClientsCell, DatesCell, HealthCell, NameCell, ProgressCell } from "./cells";
import { ExportButton } from "./export-button";
import { HealthMark } from "./health";
import { HealthDialog } from "./health-dialog";
import { HEALTHS, NO_QUERY, SORTS, choicesOf, healthOf, matches, readQuery, shownRows, writeQuery } from "./query";
import type { THealthKey, TQuery, TSort } from "./query";
import { useProjectsOverview } from "./use-overview";
import { ViewsMenu } from "./views-menu";

const ANYBODY = "any";

/** Every project that the reader may open: how it is doing, how far it is, its dates and its budget. */
export function ProjectsOverview() {
  const { t } = useTranslation();
  const { data, error, mutate } = useProjectsOverview();
  if (error && !data) return <CouldNotLoad title={t("pz-projects-overview:could_not_load")} retry={mutate} />;
  if (!data)
    return (
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="64px" />
        <Loader.Item height="48px" />
        <Loader.Item height="48px" />
        <Loader.Item height="48px" />
      </Loader>
    );
  if (data.results.length === 0)
    return (
      <EmptyStateDetailed
        align="center"
        assetKey="project"
        title={t("pz-projects-overview:empty.title")}
        description={t("pz-projects-overview:empty.text")}
      />
    );
  return <Board data={data} onChange={(next) => void mutate(next, { revalidate: false })} />;
}

function Board({ data, onChange }: { data: TProjectsOverview; onChange: (data: TProjectsOverview) => void }) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const [changing, setChanging] = useState<TProjectRow | null>(null);
  const query = readQuery(params);
  const rows = shownRows(data.results, query, currentLocale);
  const hasMoney = data.results.some(({ money }) => money);
  const hasClients = data.results.some(({ clients }) => clients.length > 0);

  // A page of the browser's history for each letter would be in the way.
  const change = (next: Partial<TQuery>) => setParams(writeQuery({ ...query, ...next }), { replace: true });

  const head = (name: string, sort: TSort) => {
    const isSorted = query.sort === sort;
    return (
      <button
        type="button"
        aria-label={t("pz-projects-overview:sort_by", { name })}
        onClick={() => change({ sort, isReversed: isSorted && !query.isReversed })}
        className="flex cursor-pointer items-center gap-1 rounded-xs outline-none hover:text-primary focus-visible:ring-2 focus-visible:ring-accent-strong"
      >
        {name}
        {isSorted && <Icon icon={query.isReversed ? ArrowDownOutline : ArrowUpOutline} size="sm" />}
      </button>
    );
  };
  const column = (
    key: string,
    sort: TSort | null,
    tdRender: DataTableColumn<TProjectRow>["tdRender"]
  ): DataTableColumn<TProjectRow> => {
    const content = t(`pz-projects-overview:column.${key}`);
    return { key, content, tdRender, ...(sort && { thRender: () => head(content, sort) }) };
  };
  const columns = [
    column("name", "name", (row) => (
      <div className="w-48 py-1.5">
        <NameCell project={row} workspaceSlug={workspaceSlug} />
      </div>
    )),
    column("health", "health", (row) => (
      <div className="w-34 py-1.5">
        <HealthCell project={row} onChange={() => setChanging(row)} />
      </div>
    )),
    column("progress", "progress", (row) => <ProgressCell project={row} />),
    column("ends", "ends", (row) => <DatesCell project={row} />),
    ...(hasMoney ? [column("budget", "budget", (row) => <BudgetCell project={row} />)] : []),
    column("manager", "manager", (row) =>
      row.manager ? (
        <bdi className="text-body-sm-regular text-secondary">{row.manager.name}</bdi>
      ) : (
        <span className="text-body-sm-regular text-tertiary">–</span>
      )
    ),
    ...(hasClients
      ? [column("clients", null, (row) => <ClientsCell project={row} workspaceSlug={workspaceSlug} />)]
      : []),
  ];

  return (
    <div className="flex flex-col gap-5">
      <HealthFilter rows={data.results.filter((row) => matches(row, query))} chosen={query.health} onChange={change} />
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-full sm:w-56">
          <InputField
            size="md"
            type="search"
            orientation="vertical"
            dir="auto"
            value={query.words}
            placeholder={t("pz-projects-overview:search")}
            aria-label={t("pz-projects-overview:search")}
            startIcon={<Icon icon={SearchOutline} tint="tertiary" />}
            onChange={(event) => change({ words: event.target.value })}
          />
        </div>
        <Choice
          name={t("pz-projects-overview:column.manager")}
          any={t("pz-projects-overview:any_manager")}
          options={choicesOf(data.results, "manager", currentLocale)}
          value={query.manager}
          onChange={(manager) => change({ manager })}
        />
        {hasClients && (
          <Choice
            name={t("pz-projects-overview:column.clients")}
            any={t("pz-projects-overview:any_client")}
            options={choicesOf(data.results, "clients", currentLocale)}
            value={query.client}
            onChange={(client) => change({ client })}
          />
        )}
        <div className="ms-auto flex flex-wrap gap-2">
          <ViewsMenu
            views={data.views}
            query={writeQuery(query)}
            onOpen={(saved) => setParams(saved)}
            onChanged={(views: TOverviewView[]) => onChange({ ...data, views })}
          />
          <ExportButton projects={rows.map(({ id }) => id)} />
        </div>
      </div>

      {rows.length === 0 ? (
        <div className="flex flex-col items-center gap-3 py-12 text-center">
          <p className="text-body-sm-regular text-secondary">{t("pz-projects-overview:nothing_found")}</p>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-projects-overview:show_all")}
            onClick={() => change({ ...NO_QUERY, sort: query.sort, isReversed: query.isReversed })}
          />
        </div>
      ) : (
        <>
          <div className="hidden md:block">
            <DataTable columns={columns} data={rows} keyExtractor={({ id }) => id} />
          </div>
          <div className="flex flex-col gap-3 md:hidden">
            <SelectField
              size="md"
              label={t("pz-projects-overview:sort")}
              value={query.sort}
              onValueChange={(sort) => sort && change({ sort: sort as TSort, isReversed: false })}
              options={SORTS.filter((sort) => sort !== "budget" || hasMoney).map((sort) => ({
                value: sort,
                label: t(`pz-projects-overview:column.${sort}`),
              }))}
            />
            <ul className="flex flex-col gap-3">
              {rows.map((row) => (
                <li key={row.id} className="flex flex-col gap-3 rounded-lg border border-subtle bg-surface-1 p-4">
                  <NameCell project={row} workspaceSlug={workspaceSlug} />
                  <HealthCell project={row} onChange={() => setChanging(row)} />
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <ProgressCell project={row} />
                    <DatesCell project={row} />
                  </div>
                  {row.money && <BudgetCell project={row} />}
                </li>
              ))}
            </ul>
          </div>
        </>
      )}

      {changing && (
        <HealthDialog
          project={changing}
          onClose={() => setChanging(null)}
          onSaved={(saved) => {
            onChange({ ...data, results: data.results.map((row) => (row.id === saved.id ? saved : row)) });
            setChanging(null);
            setToast({ type: "success", title: t("pz-projects-overview:change.saved") });
          }}
        />
      )}
    </div>
  );
}

type FilterProps = {
  rows: TProjectRow[];
  chosen: THealthKey[];
  onChange: (query: Partial<TQuery>) => void;
};

/** How many projects are doing how, as one line of parts. A part narrows the list to its projects. */
function HealthFilter({ rows, chosen, onChange }: FilterProps) {
  const { t } = useTranslation();
  const counts = HEALTHS.map((health) => ({
    health,
    count: rows.filter((row) => healthOf(row) === health).length,
  }));
  return (
    <div
      role="group"
      aria-label={t("pz-projects-overview:column.health")}
      className="grid grid-cols-2 gap-3 md:grid-cols-4"
    >
      {counts.map(({ health, count }) => {
        const isOn = chosen.includes(health);
        return (
          <button
            key={health}
            type="button"
            aria-pressed={isOn}
            onClick={() => onChange({ health: isOn ? chosen.filter((each) => each !== health) : [...chosen, health] })}
            className={cn(
              "flex cursor-pointer items-center justify-between gap-3 rounded-lg border px-4 py-3 transition-colors outline-none focus-visible:ring-2 focus-visible:ring-accent-strong",
              isOn ? "border-accent-strong bg-accent-subtle" : "border-subtle bg-surface-1 hover:border-strong"
            )}
          >
            <HealthMark health={health} />
            <span className={cn("text-h5-medium tabular-nums", count ? "text-primary" : "text-tertiary")}>{count}</span>
          </button>
        );
      })}
    </div>
  );
}

type ChoiceProps = {
  name: string;
  any: string;
  options: { id: string; name: string }[];
  value: string;
  onChange: (id: string) => void;
};

function Choice({ name, any, options, value, onChange }: ChoiceProps) {
  if (options.length === 0) return null;
  return (
    <div className="w-full *:w-full sm:w-48 [&_*]:min-w-0 [&_button]:w-full">
      <SelectField
        size="md"
        aria-label={name}
        value={value || ANYBODY}
        onValueChange={(id) => onChange(!id || id === ANYBODY ? "" : id)}
        options={[
          { value: ANYBODY, label: any },
          ...options.map((option) => ({ value: option.id, label: option.name })),
        ]}
      />
    </div>
  );
}
