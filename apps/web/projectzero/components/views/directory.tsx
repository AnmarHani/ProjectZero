// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import { Link, useParams, useSearchParams } from "react-router";
import useSWR from "swr";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { MoreHorizontalOutline, StarFilled, StarOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { DEFAULT_GLOBAL_VIEWS_LIST, ISSUE_LAYOUT_MAP } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { EIssueLayoutTypes, IWorkspaceView } from "@plane/types";
import { PageHead } from "@/components/core/page-title";
import { IssueLayoutIcon } from "@/components/issues/issue-layouts/layout-icon";
import { ViewListLoader } from "@/components/ui/loader/view-list-loader";
import { DeleteGlobalViewModal } from "@/components/workspace/views/delete-view-modal";
import { CreateUpdateWorkspaceViewModal } from "@/components/workspace/views/modal";
import { useFavorite } from "@/hooks/store/use-favorite";
import { useGlobalView } from "@/hooks/store/use-global-view";
import { useUser } from "@/hooks/store/user";
import useDebounce from "@/hooks/use-debounce";
import { isolated, label } from "@/projectzero/i18n/label";
import { PzApiService, type TPzError } from "@/projectzero/services/pz-api.service";
import { CouldNotLoad } from "../could-not-load";
import { DirectoryControls, DirectoryPagination } from "../directory-controls";
import { changeDirectoryQuery, readDirectoryQuery, type TDirectoryQuery } from "../directory-query";
import { viewHref } from "./links";
import { canDeleteView } from "./sharing";

type Row = {
  id: string;
  name: string;
  name_ar: string;
  layout: EIssueLayoutTypes;
  project_id: string | null;
  is_mine: boolean;
  is_favorite: boolean;
  projects: { id: string; label: string }[];
};
type Results = { results: Row[]; next_page: number | null };

class ViewsService extends PzApiService {
  list(workspace: string, { tab, page, q, project }: TDirectoryQuery) {
    return this.call<Results>("get", "/views/", undefined, {
      params: { workspace, tab, page, q: q.trim() || undefined, project: project ?? undefined },
    });
  }
}
const views = new ViewsService();

type RowProps = { row: Row; slug: string; refresh: () => void };

/** The directory contains no audience or filter data. Fetch current details only if the menu is opened. */
function WorkspaceActions({ row, slug, refresh }: RowProps) {
  const { t } = useTranslation();
  const { fetchGlobalViewDetails } = useGlobalView();
  const [view, setView] = useState<IWorkspaceView>();
  const [dialog, setDialog] = useState<"edit" | "delete">();
  const close = () => {
    setDialog(undefined);
    refresh();
  };
  const open = async () => {
    setView(undefined);
    try {
      setView(await fetchGlobalViewDetails(slug, row.id));
    } catch {
      setToast({ type: "error", title: t("pz-views:load_failed") });
      refresh();
    }
  };
  return (
    <>
      <Menu
        onOpenChange={(visible) => {
          if (visible) void open();
        }}
      >
        <MenuTrigger
          render={
            <IconButton
              size="md"
              variant="ghost"
              aria-label={t("aria_labels.common.more_actions")}
              icon={<Icon icon={MoreHorizontalOutline} />}
            />
          }
        />
        <MenuContent side="bottom" align="end">
          {!view ? (
            <MenuItem disabled label={t("common.loading")} />
          ) : (
            <>
              <MenuItem
                label={view.pz?.can_change ? t("edit") : t("pz-views:details")}
                onClick={() => setDialog("edit")}
              />
              {canDeleteView(view, false) && <MenuItem label={t("delete")} onClick={() => setDialog("delete")} />}
            </>
          )}
        </MenuContent>
      </Menu>
      {view && dialog === "edit" && <CreateUpdateWorkspaceViewModal data={view} isOpen onClose={close} />}
      {view && dialog === "delete" && <DeleteGlobalViewModal data={view} isOpen onClose={close} />}
    </>
  );
}

function ViewRow({ row, slug, refresh }: RowProps) {
  const { t, currentLocale } = useTranslation();
  const favorites = useFavorite();
  const [busy, setBusy] = useState(false);
  const name = label({ en: row.name, ar: row.name_ar }, currentLocale);
  const toggle = async () => {
    setBusy(true);
    try {
      if (row.is_favorite) {
        if (!favorites.entityMap[row.id]) await favorites.fetchFavorite(slug);
        await favorites.removeFavoriteEntity(slug, row.id);
      } else
        await favorites.addFavorite(slug, {
          entity_type: "view",
          entity_identifier: row.id,
          project_id: row.project_id,
          entity_data: { name },
        });
    } catch {
      setToast({ type: "error", title: t("pz-views:directory.favorite_failed") });
    } finally {
      setBusy(false);
      refresh();
    }
  };
  return (
    <li className="flex items-center gap-1 border-b border-subtle px-page-x hover:bg-layer-1-hover">
      <Link
        to={viewHref(slug, row.id, row.project_id)}
        className="flex min-w-0 flex-1 items-center gap-3 rounded-sm py-3 focus-visible:ring-2 focus-visible:ring-accent-strong"
      >
        <IssueLayoutIcon layout={row.layout} className="size-4 shrink-0 text-tertiary" />
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <bdi className="text-body-sm-medium wrap-anywhere text-primary">{name}</bdi>
          <span className="flex flex-wrap gap-x-3 gap-y-1 text-body-xs-regular text-secondary">
            <span>{t(ISSUE_LAYOUT_MAP[row.layout].i18n_label)}</span>
            {row.projects.map((project) => (
              <bdi key={project.id} className="wrap-anywhere">
                {project.label}
              </bdi>
            ))}
          </span>
        </span>
      </Link>
      <IconButton
        variant="ghost"
        size="lg"
        disabled={busy}
        aria-label={t(row.is_favorite ? "pz-views:directory.remove" : "pz-views:directory.add", {
          name: isolated(name),
        })}
        icon={
          row.is_favorite ? (
            <StarFilled className="size-4 text-label-yellow-icon-strong" />
          ) : (
            <StarOutline className="size-4" />
          )
        }
        onClick={() => void toggle()}
      />
      {!row.project_id && <WorkspaceActions row={row} slug={slug} refresh={refresh} />}
    </li>
  );
}

export const ViewsDirectory = observer(function ViewsDirectory() {
  const { workspaceSlug: slug } = useParams();
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const [params, setParams] = useSearchParams();
  const query = readDirectoryQuery(params);
  const change = (patch: Partial<TDirectoryQuery>) =>
    setParams(changeDirectoryQuery(query, patch), { replace: patch.q !== undefined, preventScrollReset: true });
  const search = useDebounce(query.q, 250);
  const ready = search === query.q;
  const { data, error, isValidating, mutate } = useSWR<Results, TPzError>(
    user && slug && ready ? ["pz-views", slug, user.id, currentLocale, query] : null,
    () => views.list(slug!, query),
    { keepPreviousData: false, revalidateOnMount: true, revalidateOnFocus: true, shouldRetryOnError: false }
  );
  if (!slug || !user) return <ViewListLoader />;
  const filtered = !!(query.project || query.q.trim());
  const title = t("pz-views:directory.title");
  const results = () => {
    if (!ready || isValidating) return <ViewListLoader />;
    if (query.project && (error?.code === "invalid" || error?.code === "not_found"))
      return (
        <EmptyStateDetailed
          align="center"
          title={t("pz-docs:unavailable")}
          actions={[{ label: t("pz-docs:all_projects"), onClick: () => change({ project: null }) }]}
        />
      );
    if (error) return <CouldNotLoad title={t("pz-views:directory.failed")} retry={mutate} />;
    if (!data) return <ViewListLoader />;
    if (!data.results.length)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey={filtered ? "search" : "page"}
          assetClassName="size-40"
          title={t(
            query.page > 1
              ? "pz-views:directory.later"
              : filtered
                ? "pz-views:directory.filtered"
                : "pz-views:directory.empty"
          )}
          actions={
            query.page > 1
              ? [{ label: t("pz-docs:first"), onClick: () => change({ page: 1 }) }]
              : filtered
                ? [{ label: t("pz-docs:clear"), onClick: () => change({ q: "", project: null }) }]
                : undefined
          }
        />
      );
    return (
      <>
        <ul aria-label={title}>
          {data.results.map((row) => (
            <ViewRow key={row.id} row={row} slug={slug} refresh={() => void mutate()} />
          ))}
        </ul>
        <DirectoryPagination
          query={query}
          change={change}
          nextPage={data.next_page}
          label={t("pz-views:directory.pagination")}
        />
      </>
    );
  };
  return (
    <div className="flex h-full min-h-0 w-full flex-col overflow-hidden">
      <PageHead title={title} />
      <DirectoryControls
        query={query}
        change={change}
        searchLabel={t("pz-views:search")}
        tabLabel={t("pz-views:directory.tabs")}
        tabName={(tab) =>
          tab === "mine" || tab === "shared" ? t(`pz-views:directory.${tab}`) : t(`pz-docs:tabs.${tab}`)
        }
      />
      <div className="vertical-scrollbar min-h-0 flex-1 overflow-auto" key={params.toString()}>
        {query.tab === "all" && !filtered && query.page === 1 && (
          <nav
            className="flex flex-wrap gap-2 border-b border-subtle px-page-x py-3"
            aria-label={t("pz-views:directory.builtins")}
          >
            {DEFAULT_GLOBAL_VIEWS_LIST.map((view) => (
              <Link
                className="rounded-md border border-subtle px-3 py-2 text-body-xs-medium text-secondary hover:bg-layer-1-hover focus-visible:ring-2 focus-visible:ring-accent-strong"
                key={view.key}
                to={viewHref(slug, view.key)}
              >
                {t(view.i18n_label)}
              </Link>
            ))}
          </nav>
        )}
        {results()}
      </div>
    </div>
  );
});
