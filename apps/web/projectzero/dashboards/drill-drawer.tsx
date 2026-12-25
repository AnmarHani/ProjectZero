// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useMemo, useRef, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import useSWRInfinite from "swr/infinite";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Button } from "@makeplane/propel/components/button";
import {
  Drawer,
  DrawerBody,
  DrawerHeader,
  DrawerHeaderActions,
  DrawerPanel,
} from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CalendarOutline, ClockOutline, CloseOutline, LockOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { PriorityIcon, StateGroupIcon } from "@plane/blocks/icons";
import { ERowVariant, Row } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { cn, getFileURL, renderFormattedDate } from "@plane/utils";
import { IssuePeekOverview } from "@/components/issues/peek-overview";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUser } from "@/hooks/store/user";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { rangeText } from "@/projectzero/meetings/times";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { Chip } from "@/projectzero/components/requests/chip";
import { ProjectZeroRequestPanel } from "@/projectzero/components/requests/detail/request-panel";
import { LoadMore } from "@/projectzero/components/requests/list/load-more";
import { ProjectZeroStatusChip } from "@/projectzero/components/requests/status-chip";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { durationKey } from "@/projectzero/time/duration";
import { dashboardService } from "./dashboard.service";
import { formatValue } from "./series";
import { approvalWaitMinutes, drillExpectedCount, drillItemCode, drillQuery, drillRequestNumber } from "./drill";
import type { TCardClick } from "./extensions";
import { quickParams } from "./quick";
import { useQuick } from "./quick-context";
import type { TCardItemsPage, TCardSpec, TDrillItem } from "./types";
import { useRefreshCards } from "./use-card-data";

const PAGE_SIZE = 50;

type TDrillListener = (click: TCardClick) => void;
let activeListener: TDrillListener | null = null;

/** Registered in `CARD_CLICK` to open the drill-down drawer for a chosen figure, bar, point, slice or cell. */
export function openDrillDown(click: TCardClick): boolean {
  if (click.card.kind === "text" || !activeListener) return false;
  activeListener(click);
  return true;
}

type TRowProps = {
  item: TDrillItem;
  source?: TCardSpec["source"];
  onOpen: (item: TDrillItem) => void;
};

/** One row inside the drill-down drawer, shaped like Plane's list row (code, title, state, priority, assignee, due date). */
const DrillItemRow = observer(function DrillItemRow({ item, source, onOpen }: TRowProps) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams();
  const { getProjectById } = useProject();
  const { getStateById } = useProjectState();
  const { getUserDetails } = useMember();

  const project = getProjectById(item.project_id);
  const code = drillItemCode(item, project?.identifier);
  const storedState = item.state_id ? getStateById(item.state_id) : undefined;
  const state =
    item.state ?? (storedState ? { name: storedState.name, color: storedState.color, group: storedState.group } : null);
  const priority = item.priority ?? "none";

  const assignees = useMemo(() => {
    if (item.assignees?.length) return item.assignees;
    return (item.assignee_ids ?? []).flatMap((id) => {
      const person = getUserDetails(id);
      return person ? [{ id, display_name: person.display_name, avatar_url: person.avatar_url }] : [];
    });
  }, [item.assignees, item.assignee_ids, getUserDetails]);

  if (item.kind === "availability") {
    return (
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-subtle px-4 py-3 text-body-sm-regular text-secondary">
        <bdi className="min-w-0 flex-1 basis-40 truncate text-primary">{item.name}</bdi>
        {(["free_hours", "booked_hours", "open_assignments"] as const).map((key) => (
          <span key={key} className="tabular-nums">
            {t(`pz-dashboards:editor.keys.${key}`)}{" "}
            <bdi className="text-primary">
              {formatValue(item[key], key === "open_assignments" ? null : "hours", currentLocale)}
            </bdi>
          </span>
        ))}
      </div>
    );
  }
  if (item.kind === "project_budget") {
    return (
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-subtle px-4 py-3 text-body-sm-regular text-secondary">
        <bdi className="text-caption-md-medium">{item.project_identifier}</bdi>
        <bdi className="min-w-0 flex-1 basis-40 truncate text-primary">{item.name}</bdi>
        {(["budget_amount", "spent_amount"] as const).map((key) => (
          <span key={key} className="tabular-nums">
            {t(`pz-dashboards:editor.keys.${key}`)}{" "}
            <bdi className="text-primary">{formatValue(item[key], item.currency ?? null, currentLocale)}</bdi>
          </span>
        ))}
        {!!item.unpriced_entries && (
          <span>
            {t("pz-dashboards:editor.keys.unpriced_entries")} <bdi>{item.unpriced_entries}</bdi>
          </span>
        )}
      </div>
    );
  }
  if (item.kind === "form_answer" && item.answered_on)
    return (
      <Link
        href={`/${workspaceSlug?.toString()}/forms/${item.form_id}/?tab=answers`}
        className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-subtle px-4 py-3 text-body-sm-regular text-secondary hover:bg-layer-transparent-hover"
      >
        <bdi className="min-w-0 flex-1 basis-40 truncate text-primary">{item.name}</bdi>
        <bdi>{renderFormattedDate(item.answered_on)}</bdi>
      </Link>
    );
  const [firstAssignee, ...moreAssignees] = assignees;
  const approval = item.pz?.assignment;
  const step = item.approval_step;
  const requestStatus = item.pz?.status;
  const isRequest = !!drillRequestNumber(item, source);
  const dueDate = item.target_date ? renderFormattedDate(item.target_date) : null;

  return (
    <Row
      variant={ERowVariant.HUGGING}
      className="flex border-b border-subtle bg-layer-transparent transition-colors last:border-b-transparent hover:bg-layer-transparent-hover"
    >
      <button
        type="button"
        onClick={() => onOpen(item)}
        className="flex min-h-11 w-full min-w-0 cursor-pointer flex-wrap items-center gap-x-3 gap-y-1.5 px-4 py-2.5 text-start outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
      >
        {code && <bdi className="min-w-14 shrink-0 text-caption-md-medium text-tertiary tabular-nums">{code}</bdi>}
        <bdi className="min-w-0 flex-1 basis-44 truncate text-body-xs-medium text-primary">{item.name}</bdi>
        <span className="flex min-w-0 flex-wrap items-center gap-1.5">
          {item.kind === "cycle_day" && item.snapshot_day && (
            <>
              {item.history_label && <Chip label={item.history_label} />}
              <bdi>{renderFormattedDate(`${item.snapshot_day}T12:00:00`)}</bdi>
              <Chip label={t(item.completed ? "pz-dashboards:drill.completed" : "pz-dashboards:drill.incomplete")} />
            </>
          )}
          {item.kind === "status_interval" && item.entered_at && (
            <>
              <Chip label={item.history_label || t("pz-dashboards:drill.unknown_status")} />
              <bdi>{dateAndTime(item.entered_at)}</bdi> –{" "}
              <bdi>{item.left_at ? dateAndTime(item.left_at) : t("pz-dashboards:drill.now")}</bdi>
            </>
          )}
          {item.kind === "time_entry" && (
            <>
              <bdi className="text-body-xs-medium text-primary">{item.logged_by?.display_name}</bdi>
              {item.entry_date && (
                <span className="text-body-xs-regular text-secondary">
                  {renderFormattedDate(`${item.entry_date}T12:00:00`)}
                </span>
              )}
              {item.minutes !== undefined && (
                <bdi className="text-body-xs-medium text-primary tabular-nums">{t(...durationKey(item.minutes))}</bdi>
              )}
            </>
          )}
          {item.target ? (
            <>
              <Chip label={item.target.kind} />
              <Chip label={item.target.state} />
              {item.target.due_at && (
                <Chip
                  icon={<CalendarOutline className="size-3.5 text-tertiary" />}
                  label={dateAndTime(item.target.due_at)}
                />
              )}
            </>
          ) : step ? (
            <>
              <Chip label={step.name || String(step.number)} />
              <Chip label={step.state} />
              <Chip label={step.target_state} />
              {step.due_at && (
                <Chip icon={<CalendarOutline className="size-3.5 text-tertiary" />} label={dateAndTime(step.due_at)} />
              )}
            </>
          ) : approval ? (
            <>
              <Chip label={t("pz-approvals:step", approval.step)} />
              <Chip
                icon={<ClockOutline className="size-3.5 shrink-0" aria-hidden />}
                label={t("pz-dashboards:drill.approval_wait", {
                  duration: t(...durationKey(approvalWaitMinutes(approval.waiting_since))),
                })}
                tooltip={dateAndTime(approval.waiting_since)}
              />
            </>
          ) : requestStatus ? (
            <ProjectZeroStatusChip status={{ ...requestStatus, phrase: requestStatus.phrase ?? requestStatus.label }} />
          ) : (
            state && (
              <Chip
                icon={<StateGroupIcon stateGroup={state.group} color={state.color} className="size-3.5" />}
                label={state.name}
              />
            )
          )}
          {priority !== "none" && <Chip icon={<PriorityIcon priority={priority} />} label={t(priority)} />}
          {firstAssignee && (
            <Chip
              icon={
                <Avatar
                  size="2xs"
                  src={getFileURL(firstAssignee.avatar_url ?? "")}
                  alt={firstAssignee.display_name}
                  fallback={firstAssignee.display_name[0]?.toUpperCase()}
                  aria-hidden="true"
                />
              }
              label={
                moreAssignees.length > 0
                  ? t("pz-dashboards:drill.assignee_more", {
                      name: firstAssignee.display_name,
                      more: moreAssignees.length,
                    })
                  : firstAssignee.display_name
              }
            />
          )}
          {dueDate && <Chip icon={<CalendarOutline className="size-3.5 text-tertiary" />} label={dueDate} />}
          {isRequest && !step && !requestStatus && !state && (
            <span className="text-caption-sm-regular text-tertiary">{t("pz-dashboards:drill.request")}</span>
          )}
        </span>
      </button>
    </Row>
  );
});

type TDrawerProps = {
  click: TCardClick;
  isOpen: boolean;
  onClose: () => void;
  onOpenItem: (item: TDrillItem, refreshRows: () => Promise<unknown>) => void;
};

/** End-side drawer listing the items behind a chosen dashboard figure, bar, point, slice or cell. */
function ProjectZeroDrillDrawer({ click, isOpen, onClose, onOpenItem }: TDrawerProps) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const scrollRef = useRef<HTMLDivElement>(null);
  const sentinelRef = useRef<HTMLDivElement>(null);

  const { dashboard, card, result, point, empty, visitFilters } = click;
  const quick = useQuick();
  const query = useMemo(() => drillQuery(point, empty, visitFilters), [point, empty, visitFilters]);
  const filtersKey = useMemo(
    () => JSON.stringify([dashboard.filters, query.filters, quickParams(quick)]),
    [dashboard.filters, query.filters, quick]
  );

  const { data, error, size, setSize, mutate } = useSWRInfinite<TCardItemsPage, TPzError>(
    (_index, previous) =>
      user && previous?.next_cursor !== null
        ? [
            "pz-dashboard-card-items",
            user.id,
            dashboard.id,
            card.id,
            card.version,
            query.group ?? "",
            query.empty ? "empty" : "",
            filtersKey,
            previous?.next_cursor ?? "",
          ]
        : null,
    ([, , , , , , , , cursor]: string[]) =>
      dashboardService.cardItems(
        dashboard.id,
        card.id,
        { ...query, cursor: cursor || undefined, per_page: PAGE_SIZE },
        quick
      ),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );

  const rows = useMemo(() => data?.flatMap((page) => page.results), [data]);
  const hasMore = !!data?.at(-1)?.next_cursor;
  const isLoadingMore = !!data && data.length < size;
  const loadMore = () => setSize((current) => current + 1);

  // Load the next page automatically as the reader scrolls near the bottom.
  useEffect(() => {
    if (!isOpen || !hasMore || isLoadingMore || error) return;
    const root = scrollRef.current;
    const sentinel = sentinelRef.current;
    if (!root || !sentinel) return;
    const watcher = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) void setSize((current) => current + 1);
      },
      { root, rootMargin: "200px" }
    );
    watcher.observe(sentinel);
    return () => watcher.disconnect();
  }, [isOpen, hasMore, isLoadingMore, error, setSize]);

  const cardTitle = click.title || card.title || t(`pz-dashboards:card.kind.${card.kind}`);
  const groupText = empty
    ? point && !point.isOther
      ? `${point.name} · ${t("pz-dashboards:card.without_value")}`
      : t("pz-dashboards:card.without_value")
    : point && !point.isOther
      ? point.name
      : t("pz-dashboards:card.all");

  const reportedCount = data?.[0]?.total_count ?? data?.[0]?.count;
  const expectedCount = drillExpectedCount(result, point, empty);
  const count = reportedCount ?? expectedCount ?? (!hasMore && rows ? rows.length : undefined);
  const countText =
    count !== undefined
      ? card.spec.source === "cycle_history" ||
        card.spec.source === "status_history" ||
        card.spec.source === "project_budgets" ||
        card.spec.source === "availability" ||
        card.spec.source === "request_ratings" ||
        card.spec.source === "service_targets" ||
        card.spec.source === "form_answers"
        ? t(`pz-dashboards:drill.${card.spec.source}`, { count })
        : card.spec.source === "meetings"
          ? t("pz-dashboards:drill.meetings", { count })
          : card.spec.source === "pending_approvals"
            ? t("pz-dashboards:drill.pending_approvals", { count })
            : card.spec.source === "approval_steps"
              ? t("pz-dashboards:drill.approval_steps", { count })
              : card.spec.source === "time_entries"
                ? t("pz-time:panel.entries", { count })
                : t("pz-dashboards:drill.count", {
                    count,
                    formatted: new Intl.NumberFormat(currentLocale, { numberingSystem: "latn" }).format(count),
                  })
      : undefined;

  const isUnavailable = error?.code === "not_found";

  const body = () => {
    if (!rows && error) {
      if (isUnavailable) {
        return (
          <div className="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
            <EmptyStateDetailed align="center" title={t("pz-dashboards:drill.unavailable")} />
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void mutate()}
            />
          </div>
        );
      }
      return <CouldNotLoad title={t("pz-dashboards:drill.could_not_load")} retry={() => void mutate()} />;
    }
    if (!rows) {
      return (
        <Loader className="flex flex-col gap-2.5 px-4 py-3">
          {Array.from({ length: 6 }, (_, index) => (
            // oxlint-disable-next-line react/no-array-index-key -- loading skeleton placeholders
            <Loader.Item key={index} height="44px" width="100%" />
          ))}
        </Loader>
      );
    }
    if (rows.length === 0) {
      return <EmptyStateDetailed align="center" title={t("pz-dashboards:drill.empty")} />;
    }
    return (
      <>
        <div className="flex flex-col">
          {rows.map((item) =>
            item.kind === "meeting" && item.starts_at && item.ends_at ? (
              <div
                key={item.id}
                className="flex flex-wrap items-center gap-3 border-b border-subtle px-4 py-3 text-body-sm-regular text-primary"
              >
                <CalendarOutline className="size-4 text-secondary" aria-hidden />
                <bdi>{rangeText(item.starts_at, item.ends_at, currentLocale, user?.user_timezone || "UTC")}</bdi>
              </div>
            ) : (
              <DrillItemRow
                key={item.id}
                item={item}
                source={card.spec.source}
                onOpen={(row) => onOpenItem(row, mutate)}
              />
            )
          )}
        </div>
        {error && (
          <div className="flex items-center justify-between gap-2 border-t border-subtle px-4 py-3 text-body-xs-regular text-tertiary">
            <span>{t("pz-dashboards:drill.could_not_load")}</span>
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void mutate()}
            />
          </div>
        )}
        <div ref={sentinelRef} aria-hidden="true" className="h-1" />
        <LoadMore hasMore={hasMore} isLoadingMore={isLoadingMore} loadMore={loadMore} />
      </>
    );
  };

  return (
    <Drawer open={isOpen} swipeDirection="right" onOpenChange={(open) => !open && onClose()}>
      <DrawerPanel variant="overlay" side="end" size="md" backdrop aria-label={cardTitle}>
        <DrawerHeader>
          <DrawerHeaderActions side="start">
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={t("close")}
              onClick={onClose}
              icon={<Icon icon={CloseOutline} />}
            />
          </DrawerHeaderActions>
        </DrawerHeader>
        <div className="flex shrink-0 flex-col gap-1 border-b border-subtle px-5 pb-3">
          <h2 className="text-h5-medium break-words text-primary">
            <bdi>{cardTitle}</bdi>
          </h2>
          <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-body-xs-regular text-secondary">
            <bdi className="font-medium text-primary">{groupText}</bdi>
            {countText && (
              <>
                <span aria-hidden="true" className="text-tertiary">
                  ·
                </span>
                <span className="text-tertiary tabular-nums">{countText}</span>
              </>
            )}
          </p>
          {result?.scope_notice && (
            <p className="flex items-center gap-1.5 pt-1 text-caption-md-regular text-tertiary">
              <Icon icon={LockOutline} tint="tertiary" />
              <span>{t("pz-dashboards:page.scope")}</span>
            </p>
          )}
        </div>
        <DrawerBody
          render={
            <div
              ref={scrollRef}
              className={cn("vertical-scrollbar scrollbar-sm min-h-0 flex-1 overflow-y-auto px-0 py-0")}
            />
          }
        >
          {body()}
        </DrawerBody>
      </DrawerPanel>
    </Drawer>
  );
}

/** Mounted on the dashboard page to host the drill-down drawer, work item peek view and request panel. */
export const ProjectZeroDrillDrawerHost = observer(function ProjectZeroDrillDrawerHost({
  workspaceSlug,
  dashboardId,
}: {
  workspaceSlug: string;
  dashboardId: string;
}) {
  const [activeClick, setActiveClick] = useState<TCardClick | null>(null);
  const [openRequest, setOpenRequest] = useState<{ number: string; onDone?: () => Promise<void> } | null>(null);
  const refreshCards = useRefreshCards(dashboardId);
  const { peekIssue, setPeekIssue } = useIssueDetail();

  useEffect(() => {
    activeListener = (click) => {
      setOpenRequest(null);
      setPeekIssue(undefined);
      if (click.item) {
        setActiveClick(null);
        const number = drillRequestNumber(click.item, click.card.spec.source);
        if (number) setOpenRequest({ number });
        else
          setPeekIssue({
            workspaceSlug,
            projectId: click.item.project_id,
            issueId: click.item.issue_id ?? click.item.id,
          });
      } else setActiveClick(click);
    };
    return () => {
      activeListener = null;
    };
  }, [setPeekIssue, workspaceSlug]);

  useEffect(() => {
    setActiveClick(null);
    setOpenRequest(null);
    setPeekIssue(undefined);
    return () => setPeekIssue(undefined);
  }, [dashboardId, setPeekIssue]);

  const openItem = (item: TDrillItem, refreshRows: () => Promise<unknown>) => {
    const requestNumber = drillRequestNumber(item, activeClick?.card.spec.source);
    if (requestNumber) {
      const afterDecision = async () => {
        // The clicked total predates this decision. Use the refreshed rows when the panel closes.
        setActiveClick((click) => click && { ...click, result: undefined });
        await Promise.all([refreshRows(), refreshCards()]);
      };
      setOpenRequest({ number: requestNumber, onDone: item.pz?.assignment ? afterDecision : undefined });
      return;
    }
    setPeekIssue({ workspaceSlug, projectId: item.project_id, issueId: item.issue_id ?? item.id });
  };

  return (
    <>
      {activeClick && (
        <ProjectZeroDrillDrawer
          click={activeClick}
          isOpen={!openRequest && !peekIssue}
          onClose={() => setActiveClick(null)}
          onOpenItem={openItem}
        />
      )}
      {openRequest && <ProjectZeroRequestPanel {...openRequest} onClose={() => setOpenRequest(null)} />}
      <IssuePeekOverview storeType={EIssuesStoreType.PROJECT} />
    </>
  );
});
