// SPDX-License-Identifier: AGPL-3.0-only

import { useRef } from "react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Icon } from "@makeplane/propel/components/icon";
import { AnalyticsOutline, DashboardsOutline, LockOutline, MembersOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { ListItem, ListLayout } from "@/components/core/list";
import { ViewListLoader } from "@/components/ui/loader/view-list-loader";
import { useAppRouter } from "@/hooks/use-app-router";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { label } from "@/orgdesk/i18n/label";
import type { TDashboardRow } from "./types";
import { useDashboards } from "./use-dashboards";

export type TDashboardsTab = "mine" | "shared" | "ready-made";

const Fact = ({ icon, text }: { icon?: React.ReactNode; text: string }) => (
  <span className="flex items-center gap-1.5 text-body-xs-regular whitespace-nowrap text-tertiary">
    {icon}
    {text}
  </span>
);

/** Who else sees it, or whose it is and what one may do with it; and how many widgets it has. */
function Facts({ dashboard }: { dashboard: TDashboardRow }) {
  const { t } = useTranslation();
  const { owner } = dashboard;
  const whose = dashboard.is_mine ? (
    <Fact
      icon={<Icon icon={dashboard.is_shared ? MembersOutline : LockOutline} tint="tertiary" />}
      text={t(dashboard.is_shared ? "od-dashboards:list.shared" : "od-dashboards:list.only_you")}
    />
  ) : (
    <>
      {owner && !dashboard.owner_gone ? (
        <Fact
          icon={<Avatar size="2xs" alt={owner.display_name} fallback={owner.display_name[0]?.toUpperCase()} />}
          text={owner.display_name}
        />
      ) : (
        <Fact text={t("od-dashboards:list.owner_gone")} />
      )}
      <Fact text={t(dashboard.can_edit ? "od-dashboards:list.can_edit" : "od-dashboards:list.can_view")} />
    </>
  );
  return (
    <>
      {whose}
      <Fact text={t("od-dashboards:list.widgets", { count: dashboard.card_count })} />
    </>
  );
}

function Row({ dashboard, workspaceSlug }: { dashboard: TDashboardRow; workspaceSlug: string }) {
  const { currentLocale } = useTranslation();
  const { isMobile } = usePlatformOS();
  const parentRef = useRef<HTMLDivElement>(null);
  return (
    <ListItem
      title={label(dashboard.name, currentLocale)}
      itemLink={`/${workspaceSlug}/dashboards/${dashboard.id}/`}
      prependTitleElement={<DashboardsOutline className="size-4 text-tertiary" />}
      actionableItems={<Facts dashboard={dashboard} />}
      isMobile={isMobile}
      parentRef={parentRef}
    />
  );
}

/** Plane's two Analytics pages, until the ready-made dashboards exist. */
function ReadyMade({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const { isMobile } = usePlatformOS();
  const overview = useRef<HTMLDivElement>(null);
  const workItems = useRef<HTMLDivElement>(null);
  const pages = [
    { key: "overview", ref: overview, href: `/${workspaceSlug}/analytics/overview/` },
    { key: "work_items", ref: workItems, href: `/${workspaceSlug}/analytics/work-items/` },
  ];
  return (
    <ListLayout>
      <p className="px-page-x py-3 text-body-xs-regular text-tertiary">{t("od-dashboards:ready.about")}</p>
      {pages.map(({ key, ref, href }) => (
        <ListItem
          key={key}
          title={t(`od-dashboards:ready.${key}`)}
          itemLink={href}
          prependTitleElement={<AnalyticsOutline className="size-4 text-tertiary" />}
          actionableItems={<Fact text={t(`od-dashboards:ready.${key}_text`)} />}
          isMobile={isMobile}
          parentRef={ref}
        />
      ))}
    </ListLayout>
  );
}

type Props = { tab: TDashboardsTab; workspaceSlug: string; onCreate: () => void };

/** The rows of one tab, with their loading, empty and error states. */
export function OrgdeskDashboardList({ tab, workspaceSlug, onCreate }: Props) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { data, error, mutate } = useDashboards();

  if (tab === "ready-made") return <ReadyMade workspaceSlug={workspaceSlug} />;
  if (!data && error) return <CouldNotLoad title={t("od-dashboards:list.could_not_load")} retry={mutate} />;
  if (!data) return <ViewListLoader />;

  const rows = data.filter(({ is_mine }) => is_mine === (tab === "mine"));
  if (!rows.length)
    return tab === "mine" ? (
      <EmptyStateDetailed
        align="center"
        assetKey="dashboard"
        assetClassName="size-40"
        title={t("od-dashboards:empty.mine")}
        description={t("od-dashboards:empty.mine_text")}
        actions={[
          { label: t("od-dashboards:new"), onClick: onCreate },
          {
            label: t("od-dashboards:empty.look"),
            variant: "secondary",
            onClick: () => router.push(`/${workspaceSlug}/dashboards/?tab=ready-made`),
          },
        ]}
      />
    ) : (
      <EmptyStateDetailed
        align="center"
        assetKey="dashboard"
        assetClassName="size-40"
        title={t("od-dashboards:empty.shared")}
        description={t("od-dashboards:empty.shared_text")}
      />
    );
  return (
    <ListLayout>
      {rows.map((dashboard) => (
        <Row key={dashboard.id} dashboard={dashboard} workspaceSlug={workspaceSlug} />
      ))}
    </ListLayout>
  );
}
