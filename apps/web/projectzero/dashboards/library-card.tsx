// SPDX-License-Identifier: AGPL-3.0-only

import { useRef } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  DashboardsOutline,
  LockOutline,
  MembersOutline,
  PinFilled,
  PinOutline,
  ProjectsOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ListItem } from "@/components/core/list";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { label } from "@/projectzero/i18n/label";
import { BoardDrawing } from "./drawing";
import type { TDashboardRow } from "./types";
import { usePin } from "./use-dashboard-actions";

type Props = { dashboard: TDashboardRow; workspaceSlug: string };

export const Drawing = ({ cards, className }: { cards: TDashboardRow["drawing"]; className?: string }) => (
  <div className={cn("flex items-center justify-center bg-accent-subtle", className)}>
    {cards?.length ? (
      <BoardDrawing cards={cards} />
    ) : (
      <div className="grid aspect-[240/152] w-full place-items-center">
        <DashboardsOutline aria-hidden className="size-8 text-placeholder" />
      </div>
    )}
  </div>
);

const Fact = ({ icon, children }: { icon: ReactNode; children: ReactNode }) => (
  <span className="flex min-w-0 items-center gap-1.5 text-body-xs-regular whitespace-nowrap text-tertiary">
    {icon}
    <span className="truncate">{children}</span>
  </span>
);

/** Who sees it, or whose it is. */
function Audience({ dashboard }: { dashboard: TDashboardRow }) {
  const { t } = useTranslation();
  const { owner } = dashboard;
  if (dashboard.ready_made) return null;
  if (dashboard.project)
    return (
      <Fact icon={<Icon icon={ProjectsOutline} size="sm" tint="tertiary" />}>
        <bdi>{dashboard.project.label}</bdi>
      </Fact>
    );
  if (dashboard.is_mine)
    return (
      <Fact icon={<Icon icon={dashboard.is_shared ? MembersOutline : LockOutline} size="sm" tint="tertiary" />}>
        {t(dashboard.is_shared ? "pz-dashboards:list.shared" : "pz-dashboards:list.only_you")}
      </Fact>
    );
  if (!owner || dashboard.owner_gone)
    return (
      <Fact icon={<Icon icon={MembersOutline} size="sm" tint="tertiary" />}>{t("pz-dashboards:list.owner_gone")}</Fact>
    );
  return (
    <Fact icon={<Avatar size="2xs" alt="" fallback={owner.display_name[0]?.toUpperCase()} />}>
      <bdi>{owner.display_name}</bdi>
    </Fact>
  );
}

function PinButton({ dashboard, className }: { dashboard: TDashboardRow; className?: string }) {
  const { t, currentLocale } = useTranslation();
  const pin = usePin();
  if (dashboard.is_pinned === undefined) return null;
  const name = label(dashboard.name, currentLocale);
  return (
    <span className={className}>
      <IconButton
        variant="ghost"
        size="sm"
        aria-pressed={dashboard.is_pinned}
        aria-label={t("pz-dashboards:pin.named", { name })}
        icon={<Icon icon={dashboard.is_pinned ? PinFilled : PinOutline} tint="tertiary" />}
        onClick={() => void pin(dashboard)}
      />
    </span>
  );
}

const lineOf = (dashboard: TDashboardRow) => dashboard.question || dashboard.description;

/** A dashboard as one sees it when it is open, drawn small. The whole card opens it. */
export function DashboardCard({ dashboard, workspaceSlug }: Props) {
  const { currentLocale } = useTranslation();
  const line = lineOf(dashboard);
  return (
    <article className="group relative flex min-w-0 flex-col overflow-hidden rounded-lg border border-subtle bg-surface-1 transition-colors focus-within:ring-2 focus-within:ring-accent-strong hover:border-strong">
      <Drawing cards={dashboard.drawing} className="border-b border-subtle p-3" />
      <div className="flex min-w-0 flex-1 flex-col gap-1 p-3">
        <div className="flex min-h-6 items-center gap-2">
          <h3 className="min-w-0 flex-1 truncate text-body-sm-semibold text-primary">
            <Link
              href={`/${workspaceSlug}/dashboards/${dashboard.id}/`}
              className="outline-none after:absolute after:inset-0"
            >
              <bdi>{label(dashboard.name, currentLocale)}</bdi>
            </Link>
          </h3>
          <PinButton
            dashboard={dashboard}
            className={cn(
              "relative z-10",
              !dashboard.is_pinned &&
                "transition-opacity group-focus-within:opacity-100 group-hover:opacity-100 pointer-fine:opacity-0"
            )}
          />
        </div>
        {line && <p className="line-clamp-2 text-body-xs-regular text-secondary">{line}</p>}
        <div className="mt-auto pt-1 empty:hidden">{!dashboard.ready_made && <Audience dashboard={dashboard} />}</div>
      </div>
    </article>
  );
}

export function DashboardRow({ dashboard, workspaceSlug }: Props) {
  const { t, currentLocale } = useTranslation();
  const { isMobile } = usePlatformOS();
  const parentRef = useRef<HTMLDivElement>(null);
  return (
    <ListItem
      title={label(dashboard.name, currentLocale)}
      itemLink={`/${workspaceSlug}/dashboards/${dashboard.id}/`}
      prependTitleElement={<DashboardsOutline className="size-4 text-tertiary" />}
      actionableItems={
        <>
          <Audience dashboard={dashboard} />
          <span className="text-body-xs-regular whitespace-nowrap text-tertiary">
            {t("pz-dashboards:list.widgets", { count: dashboard.card_count })}
          </span>
          <PinButton dashboard={dashboard} />
        </>
      }
      isMobile={isMobile}
      parentRef={parentRef}
    />
  );
}
