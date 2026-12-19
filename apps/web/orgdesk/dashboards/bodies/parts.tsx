// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { MouseEvent, ReactNode } from "react";
import { TooltipPopup } from "@makeplane/propel/elements/tooltip";
import { useTranslation } from "@plane/i18n";
import type { TChartData, TChartLegend } from "@plane/types";
import { cn } from "@plane/utils";
import { largest } from "../series";
import type { TPoint, TSeries } from "../series";

/** Plane's chart types want every field a string or a number. A missing value is null, which recharts leaves out. */
export const chartData = (points: TPoint[]) => points as unknown as TChartData<string, string>[];

const TICK = "fill-tertiary text-body-xs-regular";
const LONGEST_TICK = 14;

/** The page's direction, for what in a chart is read rather than plotted. */
export const useDirection = () => (useTranslation().currentLocale === "ar" ? "rtl" : "ltr");

/** A legend in the page's direction, below a chart. */
export const useLegend = (): TChartLegend => {
  const direction = useDirection();
  return {
    align: "center",
    verticalAlign: "bottom",
    layout: "horizontal",
    wrapperStyles: { direction, paddingTop: 4 },
  };
};

type TTickProps = { x: number; y: number; payload: { value: string | number } };

/** A group's name under its bar or point, shortened when long. The table has it whole. */
export function XTick({ x, y, payload }: TTickProps) {
  const name = String(payload.value);
  return (
    <g transform={`translate(${x},${y})`}>
      <text y={0} dy={16} textAnchor="middle" className={TICK}>
        <title>{name}</title>
        {name.length > LONGEST_TICK ? `${name.slice(0, LONGEST_TICK - 1)}…` : name}
      </text>
    </g>
  );
}

/** Values on the axis in short form, such as 48K. The tooltip and the table have them whole. */
export function YTick({ x, y, payload }: TTickProps) {
  const { currentLocale } = useTranslation();
  const value = new Intl.NumberFormat(currentLocale, { notation: "compact", numberingSystem: "latn" }).format(
    Number(payload.value)
  );
  return (
    <g transform={`translate(${x},${y})`}>
      <text x={-4} dy={4} textAnchor="end" className={TICK}>
        {value}
      </text>
    </g>
  );
}

const Swatch = ({ color }: { color?: string }) => (
  <span className="size-2 shrink-0 rounded-xs" style={{ backgroundColor: color }} />
);

/** Plane's chart tooltip, with the values as they are read and the combined value as one more line. */
export function ChartTooltip({
  active,
  payload,
  series,
  onActivePoint,
}: {
  active?: boolean;
  payload: unknown;
  series: TSeries;
  onActivePoint?: (point: TPoint | null) => void;
}) {
  const direction = useDirection();
  const point = (payload as { payload?: TPoint }[] | undefined)?.[0]?.payload;
  useEffect(() => {
    onActivePoint?.(active && point ? point : null);
  }, [active, point, onActivePoint]);
  if (!active || !point) return null;
  const lines = [
    ...series.series.map(({ key, label, color }) => ({ key, label, color, text: point.text[key] })),
    ...(series.combined
      ? [{ key: "combined", label: series.combined.label, color: undefined, text: point.text.combined }]
      : []),
  ];
  return (
    <TooltipPopup layout="stacked" render={<div dir={direction} className="flex w-[14rem] flex-col" />}>
      <p className="w-full shrink-0 truncate border-b border-subtle pb-2 text-caption-sm-medium text-primary">
        {point.name}
      </p>
      {lines.map(({ key, label, color, text }) => (
        <div key={key} className="flex w-full items-center gap-2 text-caption-sm-regular">
          <Swatch color={color} />
          <span className="truncate text-tertiary">{label}</span>
          <span className="ms-auto shrink-0 text-caption-sm-medium text-secondary">{text}</span>
        </div>
      ))}
    </TooltipPopup>
  );
}

/**
 * Group names as short as the width of a bar's place needs. The chart leaves out every name that it measures as too
 * long for its place, so a name it is given must fit. The tooltip and the table have the names whole.
 */
export function fitNames(points: TPoint[], width: number) {
  const letters = Math.max(4, Math.floor((width - 56) / Math.max(1, points.length) / 9));
  return points.map((point) => ({
    ...point,
    tick: point.name.length > letters ? `${point.name.slice(0, letters - 1)}…` : point.name,
  }));
}

/** Finds the clicked chart element's index inside its Recharts layer, returning the matching point. */
export function pointFromClick(
  event: MouseEvent<HTMLElement>,
  itemSelector: string,
  listSelector: string,
  points: TPoint[]
): TPoint | undefined {
  const target = event.target instanceof Element ? event.target.closest(itemSelector) : null;
  if (!target) return undefined;
  const list = target.closest(listSelector);
  if (!list) return undefined;
  const items = Array.from(list.querySelectorAll(itemSelector));
  const index = items.indexOf(target);
  return index >= 0 ? points[index] : undefined;
}

type TFrameProps = {
  kind: "bar" | "line" | "pie";
  series: TSeries;
  onPick?: (point: TPoint) => void;
  children: (width: number) => ReactNode;
};

/**
 * A chart, drawn from left to right in both languages like every plotted axis, with the sentence a screen reader
 * hears in its place and keyboard focus stops for each bar, point or slice. Its table is one menu entry away.
 */
export function ChartFrame({ kind, series, onPick, children }: TFrameProps) {
  const { t } = useTranslation();
  const top = largest(series.points);
  const chart = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!chart.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(chart.current);
    return () => observer.disconnect();
  }, []);
  return (
    <figure className="relative flex size-full min-h-0 flex-col">
      <figcaption className="sr-only">
        {t(`od-dashboards:card.summary.${kind}`, {
          count: series.rows.length,
          label: top?.name ?? "",
          value: top?.text.m0 ?? "",
        })}
      </figcaption>
      <div
        ref={chart}
        dir="ltr"
        aria-hidden
        className={cn(
          "min-h-0 flex-1",
          onPick &&
            "[&_.recharts-bar-rectangle]:cursor-pointer [&_.recharts-dot]:cursor-pointer [&_.recharts-legend-item]:cursor-pointer [&_.recharts-pie-sector]:cursor-pointer"
        )}
      >
        {width > 0 && children(width)}
      </div>
      {onPick && series.points.length > 0 && (
        <div role="group" aria-label={t("od-dashboards:card.chart_items")}>
          {series.points.map((point) => {
            const summary = `${point.name} · ${point.text.m0}`;
            return (
              <button
                key={point.key}
                type="button"
                aria-label={summary}
                onClick={() => onPick(point)}
                className="sr-only focus:not-sr-only focus:absolute focus:inset-x-2 focus:bottom-1 focus:z-20 focus:flex focus:w-fit focus:max-w-[calc(100%-1rem)] focus:items-center focus:gap-1.5 focus:rounded-md focus:border-sm focus:border-accent-strong focus:bg-surface-1 focus:px-2.5 focus:py-1 focus:text-caption-md-medium focus:text-primary focus:shadow-overlay-200 focus:ring-2 focus:ring-accent-strong focus:outline-none"
              >
                <span className="truncate">{summary}</span>
              </button>
            );
          })}
        </div>
      )}
      {series.more > 0 && (
        <p className="shrink-0 pt-1 text-body-xs-regular text-tertiary">
          {t("od-dashboards:card.more", { count: series.more })}
        </p>
      )}
    </figure>
  );
}
