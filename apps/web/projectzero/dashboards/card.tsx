// SPDX-License-Identifier: AGPL-3.0-only

import { memo, useEffect, useMemo, useState } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  Menu,
  MenuContent,
  MenuGroup,
  MenuItem,
  MenuLabel,
  MenuSeparator,
  MenuTrigger,
} from "@makeplane/propel/components/menu";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  BarOutline,
  FilterOutline,
  InfoOutline,
  MoreHorizontalOutline,
  RefreshOutline,
  TableOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { label } from "@/projectzero/i18n/label";
import { useDashboardEditor } from "./editor/context";
import { CUSTOM_KEY_RE, describe, hasOwnFilters } from "./editor/spec";
import type { TSource } from "./editor/spec";
import { ProjectZeroMoveItems, useCanArrange } from "./grid/move-menu";
import { ProjectZeroWidgetHeader } from "./grid/widget-header";
import { CircleBody, RankedBody, SegmentedBody } from "./bodies/breakdown";
import { CalendarBody } from "./bodies/calendar";
import { GoalBody } from "./bodies/goal";
import { NumberBody } from "./bodies/number";
import { useWidth } from "./bodies/parts";
import { PlotBody } from "./bodies/plot";
import { ProgressBody } from "./bodies/progress";
import { CardMessage, CardSkeleton, EmptyMessage } from "./bodies/states";
import { TableBody } from "./bodies/table";
import { TaskListBody } from "./bodies/task-list";
import { TextBody } from "./bodies/text";
import { TimelineBody } from "./bodies/timeline";
import { WorkloadBody } from "./bodies/workload";
import { looksLikeList } from "./chart-display";
import { CARD_CLICK, CARD_MENU } from "./extensions";
import { useQuick } from "./quick-context";
import { isZeroCount, MOST_PARTS, toSeries } from "./series";
import type { TPoint, TSeries } from "./series";
import { useCardData } from "./use-card-data";
import { useSourceFields, useSourceProperties } from "./use-dashboard-properties";
import { describeFilters } from "./visit-filters";
import type { TCard, TCardResult, TDashboard, TDrillItem, TFilterTree } from "./types";

const CHARTS = new Set(["bar", "line", "pie"]);

type TCardPreviewState = {
  result: TCardResult | undefined;
  isLoading: boolean;
  error: string | undefined;
};

type Props = {
  dashboard: TDashboard;
  card: TCard;
  visitFilters?: TFilterTree;
  /** When set, shows live editor preview numbers instead of fetching the saved card. */
  preview?: TCardPreviewState;
  /** True for an unsaved widget rendered behind the open editor drawer. */
  isUnsavedPreview?: boolean;
  draftHeader?: React.ReactNode;
  /** Told every answer, so that the page can say when the numbers are from and whether some were left out. */
  onResult?: (cardId: string, result: TCardResult | undefined) => void;
};

/** That the widget counts only some, and which ones for whoever asks. */
function FilteredMark({ source, filters }: { source: TSource; filters: TFilterTree }) {
  const { t, currentLocale } = useTranslation();
  const properties = useSourceProperties(source);
  const summary = useMemo(
    () => describeFilters(filters, properties, currentLocale) || t("pz-dashboards:filters.filtered"),
    [filters, properties, currentLocale, t]
  );
  return (
    <Tooltip label={summary}>
      <span
        role="img"
        aria-label={summary}
        // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- lets keyboard users read the filter tooltip
        tabIndex={0}
        className="flex size-6 shrink-0 items-center justify-center rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
      >
        <Icon icon={FilterOutline} size="sm" tint="tertiary" />
      </span>
    </Tooltip>
  );
}

/** One widget of a dashboard. It asks for its own numbers and draws them with Plane's charts. */
export const ProjectZeroDashboardCard = memo(function ProjectZeroDashboardCard(props: Props) {
  const { dashboard, card, visitFilters, preview, isUnsavedPreview, onResult } = props;
  const { t, currentLocale } = useTranslation();
  const editor = useDashboardEditor();
  const calendarMonth = card.kind === "calendar" ? editor?.months[card.id] : undefined;
  const query = useCardData(
    dashboard.id,
    card,
    visitFilters,
    !preview,
    dashboard.filters,
    card.kind !== "calendar",
    calendarMonth
  );
  const result = preview ? preview.result : query.data;
  const error = preview ? preview.error : query.error;
  const isValidating = preview ? preview.isLoading : query.isValidating;
  const [asTable, setAsTable] = useState(false);
  const canArrange = useCanArrange();
  const quick = useQuick();
  const [frame, width] = useWidth<HTMLDivElement>();
  const groupedBy = card.spec.group_by;
  const series = useMemo(
    () => (result && !result.error ? toSeries(result, currentLocale, groupedBy) : undefined),
    [result, currentLocale, groupedBy]
  );

  useEffect(() => {
    if (!preview) onResult?.(card.id, query.data);
  }, [card.id, query.data, onResult, preview]);

  const needsLabels =
    !card.title &&
    (CUSTOM_KEY_RE.test(card.spec.group_by?.key ?? "") ||
      CUSTOM_KEY_RE.test(card.spec.date_key ?? "") ||
      card.spec.measures?.some((m) => m.fn !== "count" && CUSTOM_KEY_RE.test(m.key)));
  const { fields } = useSourceFields(card.spec.source ?? "work_items", !!needsLabels);
  const field = (key: string) => {
    const match = fields.find((item) => item.key === key);
    return match ? label(match.name, currentLocale) : "";
  };
  const title =
    card.title ||
    (card.kind === "text" ? t("pz-dashboards:card.kind.text") : describe(card.spec, { field }, currentLocale));
  const hasNumbers = !!series && !!result && result.total.count > 0;
  const canSwap = CHARTS.has(card.kind) && hasNumbers;
  const pick =
    !preview && CARD_CLICK.length
      ? (point?: Pick<TPoint, "key" | "name" | "isOther">, options?: { empty?: boolean }) => {
          if (point?.isOther && canSwap) {
            setAsTable(true);
            return;
          }
          CARD_CLICK.some((handle) =>
            handle({ dashboard, card, title, result, visitFilters, point, empty: options?.empty })
          );
        }
      : undefined;

  const openItem =
    pick &&
    ((item: TDrillItem) => CARD_CLICK.some((handle) => handle({ dashboard, card, title, result, visitFilters, item })));

  const isTall = card.layout.h > 1;
  const drawn = (shown: TSeries) => {
    const table = { series: shown, groupedBy: groupedBy?.key, onPick: pick };
    if (asTable && canSwap) return <TableBody {...table} />;
    const parts = { series: shown, groupedBy: groupedBy?.key, onPick: pick };
    switch (card.kind) {
      case "bar":
        return looksLikeList(card.spec, shown, width) ? (
          <RankedBody {...parts} />
        ) : (
          <PlotBody mark="column" {...parts} />
        );
      case "line":
        return <PlotBody mark="line" {...parts} />;
      case "pie":
        if (card.spec.display === "battery") return <SegmentedBody {...parts} truncated={!!result?.truncated} />;
        if (shown.points.length > MOST_PARTS || shown.series.length > 1) return <RankedBody {...parts} />;
        return <CircleBody {...parts} solid={card.spec.display === "pie"} />;
      case "goal":
      case "progress": {
        const Body = card.kind === "goal" ? GoalBody : ProgressBody;
        return <Body series={shown} spec={card.spec} title={title} isTall={isTall} onPick={pick && (() => pick())} />;
      }
      default:
        return <TableBody {...table} />;
    }
  };

  const body = () => {
    if (card.kind === "text")
      return (
        <TextBody dashboard={dashboard} cardId={card.id} visitFilters={visitFilters} text={card.spec.text ?? ""} />
      );
    if ((typeof error === "object" && error?.code === "forbidden") || result?.error?.code === "forbidden")
      return <CardMessage text={t("pz-dashboards:widgets.forbidden")} />;
    if (!result) {
      if (error) {
        return (
          <CardMessage
            text={typeof error === "string" ? error : t("pz-dashboards:card.could_not_load")}
            retry={preview ? undefined : () => void query.refresh()}
          />
        );
      }
      return <CardSkeleton card={card} />;
    }
    if (result.error) return <CardMessage text={result.error.message} />;
    if (card.kind === "calendar" && result.from && result.days) {
      return (
        <CalendarBody
          firstDay={result.history?.first_day}
          from={result.from}
          counts={result.days}
          onMonth={preview || !editor ? undefined : (next) => editor.selectMonth(card.id, next)}
          source={card.spec.source}
          onDay={pick && ((day) => pick({ ...day, isOther: false }))}
        />
      );
    }
    if (card.kind === "timeline" && result.bars) {
      if (!result.bars.length) return <CardMessage text={t("pz-dashboards:timeline.empty")} />;
      return (
        <TimelineBody
          result={result}
          onPick={
            pick &&
            ((bar) =>
              card.spec.show === "tasks"
                ? openItem?.({ id: bar.key, project_id: bar.project_id, name: bar.label, code: bar.ref })
                : pick({ key: bar.key, name: bar.label, isOther: false }))
          }
        />
      );
    }
    if (card.kind === "workload" && result.people) {
      if (!result.people.length) return <CardMessage text={t("pz-dashboards:workload.empty")} />;
      return <WorkloadBody result={result} onPick={pick && ((key, name) => pick({ key, name, isOther: false }))} />;
    }
    if (card.kind === "task_list" && result.rows?.length && card.spec.columns) {
      return (
        <TaskListBody
          rows={result.rows}
          columns={card.spec.columns}
          width={width}
          total={result.total.count}
          onAll={pick && (() => pick())}
          onOpen={
            openItem &&
            ((row) =>
              openItem({
                id: row.id,
                project_id: row.project_id,
                name: row.name,
                kind: row.kind,
                pz: row.pz,
                code: row.ref || row.code,
              }))
          }
        />
      );
    }
    if (series && card.kind === "number" && (hasNumbers || result.comparison || isZeroCount(result)))
      return (
        <NumberBody
          series={series}
          spec={card.spec}
          result={result}
          isTall={isTall}
          onPick={result.total.count || result.comparison ? pick : undefined}
        />
      );
    if (!series || (result.total.count === 0 && card.kind !== "goal") || (groupedBy && !series.rows.length))
      return <EmptyMessage card={card} period={result.skipped?.includes("period") ? "" : quick.period} />;
    return drawn(series);
  };

  const menuProps = {
    dashboard,
    card,
    result,
    visitFilters,
    month: card.kind === "calendar" ? (result?.from?.slice(0, 7) ?? calendarMonth) : undefined,
  };
  const visibleMenuItems = preview ? [] : CARD_MENU.filter(({ show }) => !show || show(menuProps));
  const hasMenu = !preview && (canSwap || canArrange || visibleMenuItems.length > 0);
  const isFiltered = card.kind !== "text" && hasOwnFilters(card.spec);
  const skipped = result?.skipped ?? [];
  const notes = [
    result?.report_note,
    result?.history?.note,
    result?.ignored.length ? t("pz-dashboards:card.ignored") : undefined,
  ].filter((note) => note !== undefined);
  return (
    <section
      aria-label={title}
      aria-busy={isValidating}
      data-preview={preview ? true : undefined}
      className={cn(
        "group/widget flex h-full flex-col overflow-hidden rounded-lg border-sm bg-surface-1",
        preview ? "border-accent-strong" : "border-subtle"
      )}
    >
      <ProjectZeroWidgetHeader title={props.draftHeader ?? title}>
        {isUnsavedPreview && (
          <span className="inline-flex h-5 shrink-0 items-center rounded-sm bg-accent-subtle px-1.5 text-caption-sm-medium text-primary">
            {t("pz-dashboards:editor.preview_badge")}
          </span>
        )}
        {!isTall && notes.length > 0 && (
          <Tooltip label={notes.join(" ")}>
            <span
              role="img"
              aria-label={notes.join(" ")}
              // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- lets keyboard users read the note
              tabIndex={0}
              className="flex size-6 shrink-0 items-center justify-center rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
            >
              <Icon icon={InfoOutline} size="sm" tint="tertiary" />
            </span>
          </Tooltip>
        )}
        {/* A board at rest shows only its answers. The tools come with the pointer or the focus, and stay on a touch screen. */}
        <div
          className={cn(
            "flex shrink-0 items-center gap-1",
            !canArrange &&
              "transition-opacity group-focus-within/widget:opacity-100 group-hover/widget:opacity-100 has-[[aria-expanded=true]]:opacity-100 pointer-fine:opacity-0"
          )}
        >
          {isFiltered && <FilteredMark source={card.spec.source ?? "work_items"} filters={card.spec.filters ?? {}} />}
          {hasMenu && (
            <Menu>
              <MenuTrigger
                render={
                  <IconButton
                    variant="ghost"
                    size="sm"
                    aria-label={t("pz-dashboards:card.menu", { name: title })}
                    icon={<Icon icon={MoreHorizontalOutline} />}
                  />
                }
              />
              <MenuContent side="bottom" align="end">
                {card.kind !== "text" && (
                  <MenuItem
                    icon={<Icon icon={RefreshOutline} />}
                    label={t("pz-dashboards:display.refresh")}
                    disabled={isValidating}
                    onClick={() => void query.refresh()}
                  />
                )}
                {canSwap && (
                  <MenuItem
                    icon={<Icon icon={asTable ? BarOutline : TableOutline} />}
                    label={t(asTable ? "pz-dashboards:card.as_chart" : "pz-dashboards:card.as_table")}
                    onClick={() => setAsTable((before) => !before)}
                  />
                )}
                {visibleMenuItems.map(({ key, Item }) => (
                  <Item key={key} {...menuProps} />
                ))}
                <ProjectZeroMoveItems />
                {skipped.length > 0 && (
                  <>
                    <MenuSeparator />
                    <MenuGroup>
                      <MenuLabel>
                        <span className="block max-w-56 whitespace-normal">
                          {t("pz-dashboards:card.skipped", {
                            what: new Intl.ListFormat(currentLocale).format(
                              skipped.map((name) => t(`pz-dashboards:card.skips.${name}`))
                            ),
                          })}
                        </span>
                      </MenuLabel>
                    </MenuGroup>
                  </>
                )}
              </MenuContent>
            </Menu>
          )}
        </div>
      </ProjectZeroWidgetHeader>
      {/* On a new answer the last picture stays, paler, until it arrives. */}
      <div
        ref={frame}
        className={cn(
          "min-h-0 flex-1 px-3 transition-opacity",
          isTall ? "pb-3" : "pb-2.5",
          isValidating && result && "opacity-50"
        )}
      >
        {body()}
      </div>
      {isTall &&
        notes.map((note) => (
          <p key={note} className="shrink-0 px-3 pb-2 text-caption-md-regular text-tertiary">
            {note}
          </p>
        ))}
    </section>
  );
});
