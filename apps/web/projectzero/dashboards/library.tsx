// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import Link from "next/link";
import { Button } from "@makeplane/propel/components/button";
import { AnalyticsOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { DashboardCard, DashboardRow } from "./library-card";
import { directorySections, librarySections } from "./places";
import type { TDashboardsTab, TLibraryView } from "./places";
import { matchesQuestion } from "./question-presets";
import type { TDashboardRow } from "./types";
import { useDashboards } from "./use-dashboards";

export const GRID = "grid grid-cols-[repeat(auto-fill,minmax(min(100%,248px),1fr))] gap-4";

type Props = {
  tab: TDashboardsTab;
  view: TLibraryView;
  workspaceSlug: string;
  query: string;
  project: string | null;
  isGrouped: boolean;
  onClear: () => void;
  onCreate: () => void;
};

const Heading = ({ children }: { children: ReactNode }) => (
  <h2 className="text-body-sm-semibold text-primary">{children}</h2>
);

function Rows({ rows, view, workspaceSlug }: { rows: TDashboardRow[] } & Pick<Props, "view" | "workspaceSlug">) {
  if (view === "list")
    return (
      <div className="overflow-hidden rounded-lg border border-subtle bg-surface-1 [&>*:last-child]:border-b-0">
        {rows.map((row) => (
          <DashboardRow key={row.id} dashboard={row} workspaceSlug={workspaceSlug} />
        ))}
      </div>
    );
  return (
    <div className={GRID}>
      {rows.map((row) => (
        <DashboardCard key={row.id} dashboard={row} workspaceSlug={workspaceSlug} />
      ))}
    </div>
  );
}

const Loading = () => (
  <div className={`${GRID} animate-pulse px-page-x py-5 motion-reduce:animate-none`}>
    {Array.from({ length: 8 }, (_, index) => (
      // oxlint-disable-next-line react/no-array-index-key -- frames without data
      <div key={index} className="overflow-hidden rounded-lg border border-subtle bg-surface-1">
        <div className="aspect-[240/152] bg-layer-3" />
        <div className="flex flex-col gap-2 p-3">
          <div className="h-3 w-1/2 rounded-sm bg-layer-3" />
          <div className="h-3 w-4/5 rounded-sm bg-layer-3" />
        </div>
      </div>
    ))}
  </div>
);

/** All dashboards that the reader can open: pinned, their own, shared with them, and the ready-made ones. */
export function DashboardLibrary(props: Props) {
  const { tab, view, workspaceSlug, query, project, isGrouped, onClear, onCreate } = props;
  const { t, currentLocale } = useTranslation();
  const personal = useDashboards("all");
  const readyMade = useDashboards("ready-made");
  const failed = [personal, readyMade].find(({ error, data }) => error && !data);
  if (failed) return <CouldNotLoad title={t("pz-dashboards:list.could_not_load")} retry={() => failed.mutate()} />;
  if (!personal.data || !readyMade.data) return <Loading />;

  const matches = (row: TDashboardRow) =>
    matchesQuestion(
      query,
      row.name.en ?? "",
      row.name.ar ?? "",
      row.name.label ?? "",
      row.description ?? "",
      row.question ?? "",
      row.owner?.display_name ?? ""
    );
  const own = personal.data.results.filter(matches);
  const sections =
    isGrouped && tab !== "ready-made"
      ? directorySections(own, project, true, currentLocale).map(({ id, name, rows }) => ({
          id,
          name: name || t("pz-dashboards:directory.unassigned"),
          rows,
        }))
      : librarySections(own, readyMade.data.results.filter(matches), tab, project).map(({ id, rows }) => ({
          id,
          name: t(`pz-dashboards:library.${id}`),
          rows,
        }));
  const isFiltered = !!query.trim() || !!project;
  const analytics =
    !project && (tab === "all" || tab === "ready-made")
      ? (["overview", "work_items"] as const).filter((key) =>
          matchesQuestion(query, t(`pz-dashboards:ready.${key}`), t(`pz-dashboards:ready.${key}_text`))
        )
      : [];

  if (!sections.length && !analytics.length)
    return (
      <EmptyStateDetailed
        align="center"
        assetKey="dashboard"
        assetClassName="size-40"
        title={t(
          isFiltered
            ? "pz-dashboards:directory.no_match"
            : `pz-dashboards:empty.${tab === "shared" ? "shared" : "mine"}`
        )}
        description={
          isFiltered ? undefined : t(`pz-dashboards:empty.${tab === "shared" ? "shared_text" : "mine_text"}`)
        }
        actions={
          isFiltered
            ? [{ label: t("pz-dashboards:directory.clear"), onClick: onClear }]
            : tab === "shared"
              ? undefined
              : [{ label: t("pz-dashboards:new"), onClick: onCreate }]
        }
      />
    );

  const hasOwn = personal.data.results.some((row) => row.is_mine);
  return (
    <div className="flex flex-col gap-7 px-page-x py-5">
      {tab === "all" && !isFiltered && !hasOwn && (
        <section className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-dashed border-strong px-4 py-3">
          <p className="text-body-sm-regular text-secondary">{t("pz-dashboards:library.start")}</p>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-dashboards:library.start_action")}
            onClick={onCreate}
          />
        </section>
      )}
      {sections.map(({ id, name, rows }) => (
        <section key={id} className="flex flex-col gap-3">
          {(tab === "all" || isGrouped) && (
            <Heading>
              <bdi>{name}</bdi>
            </Heading>
          )}
          <Rows rows={rows} view={view} workspaceSlug={workspaceSlug} />
        </section>
      ))}
      {analytics.length > 0 && (
        <section className="flex flex-col gap-3">
          <Heading>{t("pz-dashboards:library.analytics")}</Heading>
          <ul className="flex flex-wrap gap-2">
            {analytics.map((key) => (
              <li key={key}>
                <Link
                  href={`/${workspaceSlug}/analytics/${key === "overview" ? "overview" : "work-items"}/`}
                  title={t(`pz-dashboards:ready.${key}_text`)}
                  className="flex h-8 items-center gap-2 rounded-md border border-subtle bg-surface-1 px-3 text-body-xs-medium text-secondary outline-none hover:border-strong hover:text-primary focus-visible:ring-2 focus-visible:ring-accent-strong"
                >
                  <AnalyticsOutline aria-hidden className="size-4 text-tertiary" />
                  {t(`pz-dashboards:ready.${key}`)}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
