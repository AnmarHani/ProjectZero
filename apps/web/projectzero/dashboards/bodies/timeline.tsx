// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { WarningTriangleOutline } from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { BRAND, groupColor } from "../colors";
import type { TCardResult, TTimelineBar } from "../types";
import { spanIn, ticksOf } from "../weeks";
import { ROW, useWidth } from "./parts";

type Props = { result: TCardResult; onPick?: (bar: TTimelineBar) => void };

/** Not begun. Like the part of a project that is still to do, such a task is pale. */
const TO_DO = new Set(["backlog", "unstarted"]);

/** Projects or tasks as bars over the weeks. Time runs from left to right in both languages, as on every axis. */
export function TimelineBody({ result, onPick }: Props) {
  const { t, currentLocale } = useTranslation();
  const [plot, width] = useWidth<HTMLDivElement>();
  const { from = "", to = "", today = "", bars = [] } = result;
  const day = new Intl.DateTimeFormat(currentLocale, {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
    calendar: "gregory",
    numberingSystem: "latn",
  });
  const nameOf = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));
  const ticks = ticksOf(from, to, Math.max(2, Math.floor(width / 56)));
  const now = today >= from && today <= to ? spanIn(from, to, today, today) : null;
  const isProjects = bars.every((bar) => !bar.state_group);
  return (
    <div className="flex size-full flex-col">
      <div className="vertical-scrollbar min-h-0 flex-1 overflow-y-auto">
        <div className="grid min-h-full grid-cols-[fit-content(32%)_minmax(0,1fr)] grid-rows-[auto_1fr] gap-x-3">
          <span className="sticky top-0 z-20 h-6 bg-surface-1" />
          <div ref={plot} dir="ltr" aria-hidden className="sticky top-0 z-20 h-6 bg-surface-1">
            {ticks.map((tick) => (
              <span
                key={tick}
                className="absolute top-0.5 text-caption-sm-regular whitespace-nowrap text-tertiary"
                style={{ left: `${spanIn(from, to, tick, tick).start * 100}%` }}
              >
                <bdi>{nameOf(tick)}</bdi>
              </span>
            ))}
          </div>
          <div className="relative col-span-2 grid auto-rows-min grid-cols-subgrid content-start">
            <div dir="ltr" aria-hidden className="pointer-events-none absolute inset-0 col-start-2 col-end-3">
              {ticks.map((tick) => (
                <span
                  key={tick}
                  className="absolute inset-y-0 border-s border-subtle"
                  style={{ left: `${spanIn(from, to, tick, tick).start * 100}%` }}
                />
              ))}
              {now && (
                <span
                  className="absolute inset-y-0 z-10 border-s-2 border-accent-strong"
                  style={{ left: `${(now.start + now.width / 2) * 100}%` }}
                />
              )}
            </div>
            {bars.map((bar, index) => (
              <button
                key={bar.key}
                type="button"
                disabled={!onPick}
                onClick={() => onPick?.(bar)}
                style={{ gridRow: index + 1 }}
                className={cn(ROW, "col-span-2 col-start-1 grid min-h-8 grid-cols-subgrid items-center py-1")}
              >
                <span className="flex min-w-0 items-center gap-1.5 ps-1">
                  {bar.state_group && <StateGroupIcon stateGroup={bar.state_group} className="shrink-0" />}
                  <bdi className="line-clamp-2 min-w-0 leading-tight [overflow-wrap:anywhere]">{bar.label}</bdi>
                </span>
                <Bar bar={bar} from={from} to={to} days={`${nameOf(bar.start)} – ${nameOf(bar.end)}`} />
              </button>
            ))}
          </div>
        </div>
      </div>
      <p className="flex shrink-0 flex-wrap gap-x-4 pt-1.5 text-caption-md-regular text-tertiary">
        {now && (
          <span className="flex items-center gap-1.5">
            <span aria-hidden className="h-3 border-s-2 border-accent-strong" />
            {t("pz-dashboards:timeline.today", { date: nameOf(today) })}
          </span>
        )}
        {result.more && <span>{t("pz-dashboards:timeline.more")}</span>}
        {!!result.undated && (
          <span>
            {t(isProjects ? "pz-dashboards:timeline.undated_projects" : "pz-dashboards:timeline.undated", {
              count: result.undated,
            })}
          </span>
        )}
      </p>
    </div>
  );
}

function Bar({ bar, from, to, days }: { bar: TTimelineBar; from: string; to: string; days: string }) {
  const { t } = useTranslation();
  const { start, width, startsBefore, endsAfter } = spanIn(from, to, bar.start, bar.end);
  const color = (bar.state_group && groupColor("state__group", bar.state_group, null)) || BRAND;
  const share = bar.state_group ? Number(!TO_DO.has(bar.state_group)) : bar.total ? bar.done / bar.total : 0;
  const late =
    bar.late > 0 &&
    (bar.state_group ? t("pz-dashboards:timeline.late") : t("pz-dashboards:timeline.late_tasks", { count: bar.late }));
  const progress = bar.state_group ? "" : t("pz-dashboards:timeline.done", { done: bar.done, total: bar.total });
  // Beside the bar where the wider side is.
  const isAfter = 1 - start - width >= start;
  return (
    <span dir="ltr" className="relative h-full min-h-8" title={[days, progress, late].filter(Boolean).join(" · ")}>
      <span
        className={cn(
          "absolute top-1/2 h-4 min-w-1.5 -translate-y-1/2 overflow-hidden",
          !startsBefore && "rounded-s-sm",
          !endsAfter && "rounded-e-sm"
        )}
        style={{ left: `${start * 100}%`, width: `${width * 100}%` }}
      >
        <span className="absolute inset-0 opacity-25" style={{ backgroundColor: color }} />
        <span className="absolute inset-y-0 start-0" style={{ width: `${share * 100}%`, backgroundColor: color }} />
      </span>
      <span
        className={cn(
          "absolute top-1/2 z-10 mx-1 flex -translate-y-1/2 items-center gap-1 rounded-xs bg-surface-1/85 px-0.5 text-caption-sm-medium whitespace-nowrap"
        )}
        style={
          width > 0.75
            ? { right: "2%" }
            : isAfter
              ? { left: `${(start + width) * 100}%` }
              : { right: `${(1 - start) * 100}%` }
        }
      >
        {progress && (
          <bdi className="text-secondary tabular-nums">
            {bar.done}/{bar.total}
          </bdi>
        )}
        {late && (
          <span className="flex items-center gap-0.5 text-danger-primary">
            <Icon icon={WarningTriangleOutline} size="sm" />
            <bdi>{late}</bdi>
          </span>
        )}
      </span>
      <span className="sr-only">{[days, progress].filter(Boolean).join(", ")}</span>
    </span>
  );
}
