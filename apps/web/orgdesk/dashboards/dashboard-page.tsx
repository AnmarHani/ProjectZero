// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSWRConfig } from "swr";
import type { KeyedMutator } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import {
  DashboardsOutline,
  DeleteOutline,
  EditOutline,
  LockOutline,
  MembersOutline,
  MoreHorizontalOutline,
  RefreshOutline,
} from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Header } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { useAppRouter } from "@/hooks/use-app-router";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { NotFound } from "@/orgdesk/components/not-found";
import { label } from "@/orgdesk/i18n/label";
import type { TOdError } from "@/orgdesk/services/od-api.service";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "@/orgdesk/styles/charts.css";
import { OrgdeskDashboardCard } from "./card";
import { dashboardService } from "./dashboard.service";
import { OrgdeskDrillDrawerHost } from "./drill-drawer";
import { DASHBOARD_TOOLBAR } from "./extensions";
import { OrgdeskDashboardGrid } from "./grid/grid";
import type { TGridWidget } from "./grid/layout";
import { RenameDialog } from "./rename-dialog";
import { useRefreshCards } from "./use-card-data";
import { useDashboard } from "./use-dashboards";
import type { TCardResult, TDashboard, TLayoutPlace } from "./types";

const LAYOUT_SAVE_DELAY = 600;
const MIN_CARD_SIZE = { w: 2, h: 2 };

const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 86400],
  ["hour", 3600],
  ["minute", 60],
];

/** "Updated 2 minutes ago", counting on by itself. */
function UpdatedAgo({ time }: { time: string }) {
  const { t, currentLocale } = useTranslation();
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, (now - new Date(time).getTime()) / 1000);
  const [unit, size] = UNITS.find(([, length]) => seconds >= length) ?? ["second", 1];
  // Western digits in Arabic too, as everywhere in Plane.
  const ago = new Intl.RelativeTimeFormat(`${currentLocale}-u-nu-latn`, { numeric: "auto" }).format(
    unit === "second" ? 0 : -Math.floor(seconds / size),
    unit
  );
  return <time dateTime={time}>{t("od-dashboards:page.updated", { time: ago })}</time>;
}

function DashboardHeader({ workspaceSlug, dashboard }: { workspaceSlug: string; dashboard?: TDashboard }) {
  const { t, currentLocale } = useTranslation();
  const router = useAppRouter();
  const { mutate } = useSWRConfig();
  const refresh = useRefreshCards(dashboard?.id ?? "");
  const [isRenaming, setIsRenaming] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [isGoing, setIsGoing] = useState(false);
  const name = dashboard ? label(dashboard.name, currentLocale) : "";
  const listHref = `/${workspaceSlug}/dashboards/`;
  const reloadList = () => mutate((key) => Array.isArray(key) && key[0] === "od-dashboards");

  const remove = async () => {
    if (!dashboard) return;
    setIsGoing(true);
    try {
      await dashboardService.remove(dashboard.id);
      void reloadList();
      setToast({ type: "success", title: t("od-dashboards:delete.done", { name }) });
      router.push(listHref);
    } catch (refusal) {
      setIsGoing(false);
      setIsDeleting(false);
      setToast({ type: "error", title: (refusal as TOdError).message || t("od-common:try_again") });
    }
  };

  return (
    <>
      <Header>
        <Header.LeftItem className="min-w-0 overflow-hidden">
          <Breadcrumbs isLoading={!dashboard}>
            <Breadcrumbs.Item
              component={
                <BreadcrumbLink
                  label={t("od-dashboards:title")}
                  href={listHref}
                  icon={<DashboardsOutline className="size-4 text-tertiary" />}
                />
              }
            />
            <Breadcrumbs.Item
              component={
                <BreadcrumbLink
                  label={name}
                  icon={
                    dashboard?.is_shared ? (
                      <MembersOutline className="size-4 text-tertiary" aria-label={t("od-dashboards:list.shared")} />
                    ) : undefined
                  }
                  isLast
                />
              }
              isLast
            />
          </Breadcrumbs>
        </Header.LeftItem>
        {dashboard && (
          <Header.RightItem className="shrink-0">
            {DASHBOARD_TOOLBAR.map(({ key, Item }) => (
              <Item key={key} dashboard={dashboard} />
            ))}
            <div className="hidden sm:flex">
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                icon={<Icon icon={RefreshOutline} />}
                label={t("od-dashboards:page.refresh")}
                onClick={() => void refresh()}
              />
            </div>
            <div className="flex sm:hidden">
              <IconButton
                variant="secondary"
                size="md"
                aria-label={t("od-dashboards:page.refresh")}
                icon={<Icon icon={RefreshOutline} />}
                onClick={() => void refresh()}
              />
            </div>
            {(dashboard.can_edit || dashboard.is_mine) && (
              <Menu>
                <MenuTrigger
                  render={
                    <IconButton
                      variant="secondary"
                      size="md"
                      aria-label={t("od-dashboards:page.more")}
                      icon={<Icon icon={MoreHorizontalOutline} />}
                    />
                  }
                />
                <MenuContent side="bottom" align="end">
                  {dashboard.can_edit && (
                    <MenuItem
                      icon={<Icon icon={EditOutline} />}
                      label={t("od-dashboards:page.rename")}
                      onClick={() => setIsRenaming(true)}
                    />
                  )}
                  {dashboard.is_mine && (
                    <MenuItem
                      variant="danger"
                      icon={<Icon icon={DeleteOutline} />}
                      label={t("od-dashboards:page.delete")}
                      onClick={() => setIsDeleting(true)}
                    />
                  )}
                </MenuContent>
              </Menu>
            )}
          </Header.RightItem>
        )}
      </Header>
      {dashboard && isRenaming && (
        <RenameDialog
          dashboard={dashboard}
          onClose={() => setIsRenaming(false)}
          onRenamed={(renamed) => {
            setIsRenaming(false);
            void mutate((key) => Array.isArray(key) && key[0] === "od-dashboard" && key[2] === renamed.id, renamed, {
              revalidate: false,
            });
            void reloadList();
          }}
        />
      )}
      <ConfirmDialog
        isOpen={isDeleting}
        isSubmitting={isGoing}
        title={t("od-dashboards:delete.title", { name })}
        content={t("od-dashboards:delete.text")}
        handleClose={() => setIsDeleting(false)}
        handleSubmit={() => void remove()}
      />
    </>
  );
}

function Cards({ dashboard, onMutate }: { dashboard: TDashboard; onMutate: KeyedMutator<TDashboard> }) {
  const { t } = useTranslation();
  const [results, setResults] = useState<Record<string, TCardResult | undefined>>({});
  const onResult = useCallback(
    (id: string, result: TCardResult | undefined) =>
      setResults((before) => (before[id] === result ? before : { ...before, [id]: result })),
    []
  );

  // Track the last server-confirmed dashboard (cards + version) so failed saves roll back cleanly.
  const savedRef = useRef<TDashboard>(dashboard);
  const pendingRef = useRef<TLayoutPlace[] | null>(null);
  const inFlightRef = useRef(false);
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

  const flush = useCallback(async () => {
    if (inFlightRef.current || !pendingRef.current) return;
    const places = pendingRef.current;
    pendingRef.current = null;
    inFlightRef.current = true;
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
      const err = refusal as TOdError;
      pendingRef.current = null;
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      if (err.code === "changed_elsewhere") {
        setToast({ type: "error", title: err.message || t("od-dashboards:layout.changed_elsewhere") });
        void onMutate();
      } else {
        void onMutate(base, { revalidate: false });
        setToast({ type: "error", title: err.message || t("od-dashboards:layout.not_saved") });
      }
    } finally {
      inFlightRef.current = false;
      if (pendingRef.current && !timerRef.current) {
        timerRef.current = setTimeout(() => {
          timerRef.current = null;
          void flush();
        }, LAYOUT_SAVE_DELAY);
      }
    }
  }, [onMutate, t]);

  const onLayoutChange = useCallback(
    (nextWidgets: TGridWidget[]) => {
      const places: TLayoutPlace[] = nextWidgets.map(({ id, x, y, w, h }) => ({ card: id, x, y, w, h }));
      const byId = new Map(places.map(({ card, x, y, w, h }) => [card, { x, y, w, h }]));
      const optimistic: TDashboard = {
        ...dashboard,
        cards: dashboard.cards.map((card) => ({ ...card, layout: byId.get(card.id) ?? card.layout })),
      };
      // Hand the new places back immediately so widgets never jump back while saving.
      void onMutate(optimistic, { revalidate: false });
      pendingRef.current = places;
      if (timerRef.current) clearTimeout(timerRef.current);
      timerRef.current = setTimeout(() => {
        timerRef.current = null;
        void flush();
      }, LAYOUT_SAVE_DELAY);
    },
    [dashboard, flush, onMutate]
  );

  const widgets = useMemo<TGridWidget[]>(
    () => dashboard.cards.map(({ id, layout }) => ({ id, ...layout, min: MIN_CARD_SIZE })),
    [dashboard.cards]
  );

  const cardsById = useMemo(() => new Map(dashboard.cards.map((card) => [card.id, card])), [dashboard.cards]);
  const renderWidget = useCallback(
    (id: string) => {
      const card = cardsById.get(id);
      return card ? <OrgdeskDashboardCard dashboard={dashboard} card={card} onResult={onResult} /> : null;
    },
    [cardsById, dashboard, onResult]
  );

  const shown = dashboard.cards.flatMap(({ id }) => results[id] ?? []);
  const hasNotice = shown.some(({ scope_notice }) => scope_notice);
  const oldest = shown.reduce<string | undefined>(
    (found, { computed_at }) => (!found || computed_at < found ? computed_at : found),
    undefined
  );

  if (!dashboard.cards.length)
    return (
      <EmptyStateDetailed
        align="center"
        assetKey="dashboard"
        assetClassName="size-40"
        title={t("od-dashboards:page.empty")}
      />
    );
  return (
    <div className="flex flex-col gap-3 px-page-x py-4">
      {(hasNotice || oldest) && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-body-xs-regular text-tertiary">
          {hasNotice && (
            <p className="flex items-center gap-1.5">
              <Icon icon={LockOutline} tint="tertiary" />
              {t("od-dashboards:page.scope")}
            </p>
          )}
          {oldest && (
            <p className="ms-auto">
              <UpdatedAgo time={oldest} />
            </p>
          )}
        </div>
      )}
      <OrgdeskDashboardGrid
        widgets={widgets}
        canEdit={dashboard.can_edit}
        onChange={onLayoutChange}
        renderWidget={renderWidget}
      />
    </div>
  );
}

/** One dashboard: its header, the line about left-out items, and its widgets, each with its own numbers. */
export function OrgdeskDashboardPage({ workspaceSlug, dashboardId }: { workspaceSlug: string; dashboardId: string }) {
  const { t, currentLocale } = useTranslation();
  const { data: dashboard, error, mutate } = useDashboard(dashboardId);

  if (error?.code === "not_found") return <NotFound />;

  const body = () => {
    if (dashboard) return <Cards dashboard={dashboard} onMutate={mutate} />;
    if (error) return <CouldNotLoad title={t("od-dashboards:page.could_not_load")} retry={mutate} />;
    return (
      <Loader className="od-dashboard-cards px-page-x py-4">
        {[3, 3, 3, 3, 6, 6].map((span, index) => (
          // oxlint-disable-next-line react/no-array-index-key -- frames without data
          <div key={index} style={{ gridColumn: `span ${span}`, gridRow: `span ${span === 3 ? 2 : 4}` }}>
            <Loader.Item height="100%" width="100%" />
          </div>
        ))}
      </Loader>
    );
  };

  return (
    <>
      <PageHead title={dashboard ? label(dashboard.name, currentLocale) : t("od-dashboards:title")} />
      <AppHeader header={<DashboardHeader workspaceSlug={workspaceSlug} dashboard={dashboard} />} />
      <ContentWrapper className="bg-layer-1">{body()}</ContentWrapper>
      <OrgdeskDrillDrawerHost workspaceSlug={workspaceSlug} dashboardId={dashboardId} />
    </>
  );
}
