// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  AddOutline,
  MinusOutline,
  CalendarOutline,
  ArrowExpandOutline,
  ArrowCollapseOutline,
  LinkOutline,
} from "@makeplane/propel/icons";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { cn, renderFormattedPayloadDate } from "@plane/utils";
import { MultipleSelectGroup, MultipleSelectEntityAction } from "@/components/core/multiple-select";
import { GANTT_SELECT_GROUP } from "@/components/gantt-chart/constants";
import { GanttDnDHOC } from "@/components/gantt-chart/sidebar/gantt-dnd-HOC";
import { handleOrderChange } from "@/components/gantt-chart/sidebar/utils";
import { IssueBulkOperationsRoot } from "@/components/issues/bulk-operations";
import { IssueGanttSidebarBlock } from "@/components/issues/issue-layouts/gantt/blocks";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useIntersectionObserver } from "@/hooks/use-intersection-observer";
import useIssuePeekOverviewRedirection from "@/hooks/use-issue-peek-overview-redirection";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useTimeLineChartStore } from "@/hooks/use-timeline-chart";
import { HEADER } from "./axis";
import { intervalText } from "./interval";
import { ROW, dayOf, extent, fitScale, openingScale, scales, spanOf, type Edge, type Scale } from "./model";
import { Plot } from "./plot";
import type { Layout } from "./root";
import type { Move } from "./service";

type Props = Omit<Layout, "ids"> & {
  rows: TIssue[];
  writable: Set<string>;
  milestones: Set<string>;
  edges: Edge[];
  busy: boolean;
  edit: (id: string) => void;
  move: (data: Move) => void;
  link: (edge: Edge) => void;
};
const control =
  "min-h-8 rounded-md border border-subtle bg-surface-1 px-2.5 text-body-xs-medium text-primary hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong max-md:min-h-10";
const levels = Object.keys(scales) as Scale[];

export const Chart = observer(function Chart({
  rows,
  milestones,
  title,
  isEpic,
  bulk,
  quickAdd,
  next,
  reorder,
  ...commands
}: Props) {
  const { t, currentLocale } = useTranslation();
  const rtl = currentLocale === "ar";
  const { workspaceSlug } = useParams();
  const { handleRedirection } = useIssuePeekOverviewRedirection(isEpic);
  const { isMobile } = usePlatformOS();
  const { getStateById } = useProjectState();
  const { getBlockById } = useTimeLineChartStore();
  const container = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState<HTMLDivElement | null>(null);
  useIntersectionObserver(container, more, next, "200px");
  const [size, resize] = useState(0);
  const [full, expand] = useState(false);
  const [scale, zoom] = useState<number>(scales.week);
  const screen = useRef<{ first: number; scale: number; width: number } | null>(null);
  const jump = useRef<number | null>(null);
  const wasDated = useRef(false);
  const today = dayOf(renderFormattedPayloadDate(new Date())!);
  const range = extent(rows, today);
  const sidebar = Math.min(310, Math.round((size || 900) * (size < 640 ? 0.44 : 0.32)));
  const width = Math.max(1, size - sidebar);
  const padding = Math.max(365, Math.ceil((width * 2) / scale));
  const first = Math.min(today, range.start) - padding;
  const length = Math.ceil((Math.max(today, range.end) + padding - first + 1) * scale);
  const ids = rows.map((row) => row.id);
  const selection = ids.filter((id) => commands.writable.has(id));
  const byId = new Map(rows.map((row) => [row.id, row]));
  const linked = new Set(commands.edges.flatMap((edge) => [edge.from, edge.to]));
  const plots = rows.map((task) => {
    const state = getStateById(task.state_id);
    const group = state?.group ?? task.state__group;
    const complete = !!task.completed_at || group === "completed";
    const late = !!task.target_date && !complete && group !== "cancelled" && dayOf(task.target_date) < today;
    return {
      id: task.id,
      milestone: milestones.has(task.id),
      name: task.name,
      start_date: task.start_date,
      target_date: task.target_date,
      complete,
      late,
      color: state?.color,
    };
  });
  const available = plots.some((item) => !!spanOf(item));
  const open = (id: string) => handleRedirection(workspaceSlug?.toString(), byId.get(id), isMobile);

  useLayoutEffect(() => {
    const element = container.current;
    if (!element) return;
    const measure = () => resize(element.clientWidth);
    const watcher = new ResizeObserver(measure);
    watcher.observe(element);
    measure();
    return () => watcher.disconnect();
  }, []);
  useLayoutEffect(() => {
    const element = container.current;
    if (!element || !size) return;
    // The items arrive after the chart. It opens with all of them in sight, and stays where the reader is from then on.
    const old = wasDated.current ? screen.current : null;
    if (available && !wasDated.current) {
      wasDated.current = true;
      const level = openingScale(range, width);
      if (level !== scale) {
        jump.current = Math.min((range.start + range.end + 1) / 2, range.start + (width * 0.45) / level);
        zoom(level);
        return;
      }
    }
    const center = old
      ? old.first + (element.scrollLeft + old.width / 2) / old.scale
      : Math.min((range.start + range.end + 1) / 2, range.start + (width * 0.34) / scale);
    element.scrollLeft = ((jump.current ?? center) - first) * scale - width / 2;
    jump.current = null;
    screen.current = { first, scale, width };
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- `range` is made anew each time, its two ends are listed
  }, [available, first, range.start, range.end, scale, size, width]);
  const focus = (day: number, level = scale) => {
    if (level !== scale) {
      jump.current = day;
      zoom(level);
    } else if (container.current) container.current.scrollLeft = (day - first) * scale - width / 2;
  };
  const onDrop = useCallback(
    (from?: string, to?: string, last = false) => {
      if (reorder)
        handleOrderChange(
          from,
          to,
          last,
          rows.map((task) => task.id),
          getBlockById,
          reorder
        );
    },
    [rows, reorder, getBlockById]
  );
  const preset = levels.find((level) => scales[level] === scale);
  const header = (
    <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-subtle px-3 py-2">
      <div className="flex items-center gap-2">
        <div className="flex items-center rounded-lg border border-subtle bg-surface-1 p-0.5">
          <IconButton
            data-zoom-out
            size="md"
            variant="ghost"
            aria-label={t("pz-timeline:out")}
            icon={<MinusOutline />}
            disabled={scale <= 0.01}
            onClick={() => zoom(Math.max(0.01, scale / 1.5))}
          />
          <SelectField<Scale>
            size="md"
            width="fit"
            variant="ghost"
            aria-label={t("pz-timeline:scale")}
            placeholder={`${Math.round((scale / scales.week) * 100)}%`}
            value={preset ?? null}
            onValueChange={(key) => key && zoom(scales[key])}
            options={levels.map((key) => ({ value: key, label: t(`pz-timeline:scale_${key}`) }))}
          />
          <IconButton
            data-zoom-in
            size="md"
            variant="ghost"
            aria-label={t("pz-timeline:in")}
            icon={<AddOutline />}
            disabled={scale >= scales.day}
            onClick={() => zoom(Math.min(scales.day, scale * 1.5))}
          />
        </div>
        <button
          type="button"
          data-timeline-fit
          className={control}
          onClick={() => focus((range.start + range.end + 1) / 2, fitScale(range, width))}
        >
          {t("pz-timeline:fit")}
        </button>
        <button type="button" data-timeline-today className={control} onClick={() => focus(today + 0.5)}>
          {t("common.today")}
        </button>
      </div>
      <div className="flex min-w-0 items-center gap-2">
        {plots.some((row) => row.milestone) && (
          <span className="inline-flex shrink-0 items-center gap-2 px-1 text-body-xs-medium text-secondary">
            <span aria-hidden="true" className="size-2.5 rotate-45 rounded-xs bg-accent-primary" />
            {t("pz-task-types:milestone")}
          </span>
        )}
        <span role="status" className="hidden text-caption-md-regular text-tertiary lg:inline">
          {commands.busy ? t("pz-timeline:saving") : commands.writable.size ? t("pz-timeline:hint") : ""}
        </span>
        <IconButton
          size="md"
          variant="secondary"
          aria-label={t("common.full_screen")}
          aria-pressed={full}
          onClick={() => expand(!full)}
          icon={full ? <ArrowCollapseOutline /> : <ArrowExpandOutline />}
        />
      </div>
    </div>
  );
  return (
    <div className={cn("flex size-full min-h-0 min-w-0 flex-col bg-surface-1", full && "fixed inset-0 z-[25]")}>
      {header}
      {!available && (
        <p className="bg-layer-1 px-4 py-2 text-body-xs-regular text-secondary">{t("pz-timeline:empty")}</p>
      )}
      <MultipleSelectGroup containerRef={container} disabled={!bulk} entities={{ [GANTT_SELECT_GROUP]: selection }}>
        {(helpers) => (
          <>
            <div
              id="gantt-container"
              ref={container}
              dir="ltr"
              tabIndex={0}
              role="region"
              aria-label={t("pz-timeline:title")}
              className="vertical-scrollbar horizontal-scrollbar min-h-0 flex-1 overflow-auto focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
            >
              <div className="flex min-h-full w-max">
                <div
                  className={cn(
                    "sticky z-10 shrink-0 border-subtle bg-surface-1",
                    rtl ? "end-0 order-last border-s" : "start-0 border-e"
                  )}
                  style={{ width: sidebar }}
                >
                  <div
                    dir={rtl ? "rtl" : "ltr"}
                    className="sticky top-0 z-[3] flex items-center justify-between gap-1 border-b border-subtle bg-surface-1 px-3 text-body-xs-medium text-secondary"
                    style={{ height: HEADER }}
                  >
                    <span className="truncate">{title}</span>
                    <span className="rounded bg-layer-1 px-1.5 text-caption-md-medium text-tertiary">
                      {rows.length}
                    </span>
                  </div>
                  {rows.map((task, index) => {
                    const { id } = task;
                    const editable = commands.writable.has(id);
                    const span = spanOf(task);
                    const late = plots[index].late;
                    const interval = intervalText(task, currentLocale) ?? "";
                    const label = late
                      ? t("pz-timeline:late", { count: today - dayOf(task.target_date!) })
                      : span
                        ? interval
                        : t("pz-timeline:undated");
                    const line = (
                      <div
                        dir={rtl ? "rtl" : "ltr"}
                        className={cn(
                          "group/task flex min-w-0 items-center gap-1 border-b border-subtle px-2 hover:bg-layer-transparent-hover",
                          helpers.getIsEntitySelected(id) && "bg-accent-primary/10"
                        )}
                        style={{ height: ROW }}
                      >
                        {bulk && editable && (
                          <MultipleSelectEntityAction groupId={GANTT_SELECT_GROUP} id={id} selectionHelpers={helpers} />
                        )}
                        <div className={cn("min-w-0 flex-1", task.parent_id && byId.has(task.parent_id) && "ps-3")}>
                          <div className="flex min-w-0 items-center gap-1.5">
                            {plots[index].milestone && (
                              <span
                                role="img"
                                title={t("pz-task-types:milestone")}
                                aria-label={t("pz-task-types:milestone")}
                                className="size-2 shrink-0 rotate-45 rounded-xs bg-accent-primary"
                              />
                            )}
                            <IssueGanttSidebarBlock issueId={id} isEpic={isEpic} />
                          </div>
                          <button
                            type="button"
                            disabled={!span}
                            title={span ? t("pz-timeline:locate") + " · " + interval : label}
                            className={cn(
                              "block max-w-full truncate rounded text-caption-sm-regular tabular-nums focus-visible:ring-2 focus-visible:ring-accent-strong enabled:hover:underline",
                              late ? "text-danger-primary" : "text-tertiary"
                            )}
                            onClick={() => span && focus((span.start + span.end + 1) / 2)}
                          >
                            <bdi>{label}</bdi>
                          </button>
                        </div>
                        {(editable || linked.has(id)) && (
                          <IconButton
                            data-timeline-edit={editable ? id : undefined}
                            disabled={commands.busy}
                            onClick={() => commands.edit(id)}
                            size="md"
                            variant="ghost"
                            aria-label={t(editable ? "pz-timeline:edit" : "pz-timeline:view", { name: task.name })}
                            icon={
                              linked.has(id) ? <LinkOutline className="text-accent-primary" /> : <CalendarOutline />
                            }
                          />
                        )}
                      </div>
                    );
                    return reorder && editable ? (
                      <GanttDnDHOC
                        key={id}
                        id={id}
                        isLastChild={index === rows.length - 1}
                        isDragEnabled
                        onDrop={onDrop}
                      >
                        {() => line}
                      </GanttDnDHOC>
                    ) : (
                      <div key={id}>{line}</div>
                    );
                  })}
                  {next && (
                    <div ref={setMore}>
                      <button type="button" className={control} onClick={next}>
                        {t("common.load_more")}
                      </button>
                    </div>
                  )}
                </div>
                <Plot
                  {...commands}
                  rows={plots}
                  open={open}
                  container={container}
                  first={first}
                  today={today}
                  scale={scale}
                  width={width}
                  length={length}
                />
              </div>
            </div>
            {quickAdd}
            {bulk && <IssueBulkOperationsRoot selectionHelpers={helpers} />}
          </>
        )}
      </MultipleSelectGroup>
    </div>
  );
});
