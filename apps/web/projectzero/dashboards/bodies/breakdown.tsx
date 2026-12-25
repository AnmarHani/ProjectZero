// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { sortBy } from "lodash-es";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { barScale, segmentShares } from "../chart-display";
import { BRAND, palette } from "../colors";
import type { TPoint, TSeries } from "../series";
import { ChartFigure, GroupMark, Legend, ROW } from "./parts";

type Props = { series: TSeries; groupedBy?: string; onPick?: (point: TPoint) => void };

/** Lying bars, the longest first and "Other" at the end. A long name gets a second line. None is cut. */
export function RankedBody({ series, groupedBy, onPick }: Props) {
  const { t } = useTranslation();
  const metric = series.combined ? "combined" : "m0";
  const ranked = sortBy(series.points, [
    (row) => row.isOther,
    // Priorities and the steps of a request have an order that everybody knows.
    (row) => (groupedBy === "priority" ? 0 : -(row[metric] ?? -Infinity)),
  ]);
  const scale = barScale(ranked.flatMap((row) => series.series.map(({ key }) => row[key])));
  const isSingle = series.series.length === 1;
  const hasMarks = isSingle && ranked.some(({ color, isOther }) => color && !isOther);
  return (
    <ChartFigure kind="bar" series={series}>
      {!isSingle && <Legend items={series.series} />}
      <div
        role="group"
        aria-label={t("pz-dashboards:card.chart_items")}
        className="vertical-scrollbar -mx-1.5 grid min-h-0 flex-1 auto-rows-[minmax(1.625rem,2.5rem)] grid-cols-[fit-content(42%)_minmax(0,1fr)_auto] gap-x-3 overflow-y-auto"
      >
        {ranked.map((row) => (
          <button
            type="button"
            key={row.key}
            disabled={!onPick}
            onClick={() => onPick?.(row)}
            className={cn(ROW, "col-span-3 grid min-h-6.5 grid-cols-subgrid items-center px-1.5")}
          >
            <span className="flex min-w-0 items-center gap-1.5">
              {hasMarks && <GroupMark groupedBy={groupedBy} point={row} color={row.color ?? BRAND} />}
              <bdi className="line-clamp-2 min-w-0 leading-tight [overflow-wrap:anywhere]" title={row.name}>
                {row.name}
              </bdi>
            </span>
            <span aria-hidden className="flex flex-col gap-0.5">
              {series.series.map(({ key, color }) => {
                const bar = scale(row[key]);
                return (
                  <span key={key} className={cn("relative", isSingle ? "h-3" : "h-2")}>
                    {bar && bar.width > 0 && (
                      <span
                        className="absolute inset-y-0 min-w-0.5 rounded-e-sm"
                        style={{
                          backgroundColor: isSingle ? (row.color ?? color) : color,
                          insetInlineStart: `${bar.start * 100}%`,
                          width: `${bar.width * 100}%`,
                        }}
                      />
                    )}
                  </span>
                );
              })}
            </span>
            <bdi className="min-w-6 text-end font-medium whitespace-nowrap tabular-nums">
              {series.combined ? row.text.combined : series.series.map(({ key }) => row.text[key]).join(" / ")}
            </bdi>
          </button>
        ))}
      </div>
    </ChartFigure>
  );
}

type TShare = { point: TPoint; color: string; share?: { ratio: number }; label: string };

function useShares(series: TSeries, points: TPoint[], isPart: boolean): { rows: TShare[]; hasShares: boolean } {
  const { t, currentLocale } = useTranslation();
  const shares = isPart ? segmentShares(points.map((row) => row.m0)) : null;
  const percent = new Intl.NumberFormat(currentLocale, {
    style: "percent",
    maximumFractionDigits: 1,
    numberingSystem: "latn",
  });
  return {
    hasShares: !!shares,
    rows: points.map((point, index) => {
      const share = shares?.[index];
      const label = !share
        ? ""
        : share.ratio > 0 && !share.rounded
          ? t("pz-dashboards:display.less_than", { amount: percent.format(0.001) })
          : percent.format(share.rounded);
      return { point, share, label, color: point.color ?? palette(index) };
    }),
  };
}

function Parts({ rows, groupedBy, onPick }: { rows: TShare[]; groupedBy?: string; onPick?: Props["onPick"] }) {
  const { t } = useTranslation();
  return (
    <div role="group" aria-label={t("pz-dashboards:card.chart_items")} className="-mx-1.5 min-w-0 flex-1">
      {rows.map(({ point, color, label }) => (
        <button
          type="button"
          key={point.key}
          className={cn(ROW, "flex min-h-7 w-full items-center gap-1.5 px-1.5")}
          disabled={!onPick}
          onClick={() => onPick?.(point)}
        >
          <GroupMark groupedBy={groupedBy} point={point} color={color} />
          <bdi className="min-w-0 flex-1 leading-tight [overflow-wrap:anywhere]">{point.name}</bdi>
          <bdi className="shrink-0 font-medium tabular-nums">{point.text.m0}</bdi>
          {label && <bdi className="w-11 shrink-0 text-end text-tertiary tabular-nums">{label}</bdi>}
        </button>
      ))}
    </div>
  );
}

/** One bar for the whole, cut into its parts, with every part named below. */
export function SegmentedBody({ series, groupedBy, onPick, truncated }: Props & { truncated: boolean }) {
  const { t } = useTranslation();
  const { rows, hasShares } = useShares(series, series.rows, !truncated);
  return (
    <ChartFigure kind="pie" series={series}>
      <div className="vertical-scrollbar flex size-full flex-col gap-2 overflow-y-auto">
        {hasShares ? (
          <div aria-hidden className="mt-1 flex h-5 shrink-0 gap-0.5 overflow-hidden rounded-sm">
            {rows.map(
              ({ point, share, color }) =>
                !!share?.ratio && (
                  // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions -- its name below opens the same, by keyboard too
                  <span
                    key={point.key}
                    className={cn("h-full min-w-0.5", onPick && "cursor-pointer hover:opacity-80")}
                    style={{ backgroundColor: color, flexGrow: share.ratio * 1000, flexBasis: 0 }}
                    onClick={() => onPick?.(point)}
                  />
                )
            )}
          </div>
        ) : (
          <p className="text-body-xs-regular text-secondary">
            {t(truncated ? "pz-dashboards:display.incomplete" : "pz-dashboards:display.unavailable")}
          </p>
        )}
        <Parts rows={rows} groupedBy={groupedBy} onPick={onPick} />
      </div>
    </ChartFigure>
  );
}

/** A ring or a full circle of at most five parts. More of them are drawn as bars, which can be compared. */
export function CircleBody({ series, groupedBy, onPick, solid }: Props & { solid: boolean }) {
  const { rows, hasShares } = useShares(series, series.points, true);
  if (!hasShares) return <RankedBody series={series} groupedBy={groupedBy} onPick={onPick} />;
  const radius = solid ? 25 : 40;
  const length = 2 * Math.PI * radius;
  let start = 0;
  return (
    <ChartFigure kind="pie" series={series}>
      {/* Beside each other where the names have room, or else below each other. */}
      <div className="@container size-full min-h-0">
        <div className="vertical-scrollbar flex size-full flex-col gap-x-4 gap-y-2 overflow-y-auto @min-[18rem]:flex-row @min-[18rem]:items-center">
          <div
            aria-hidden
            dir="ltr"
            className="relative aspect-square h-24 shrink-0 self-center @min-[18rem]:h-full @min-[18rem]:max-h-44 @min-[18rem]:max-w-[42%] @min-[18rem]:min-w-24 @min-[18rem]:shrink"
          >
            <svg viewBox="0 0 100 100" className="size-full -rotate-90">
              {rows.map(({ point, share, color }) => {
                const from = start;
                start += share?.ratio ?? 0;
                // Two units of the surface between the parts, unless there is only one.
                const drawn = Math.max(0, (share?.ratio ?? 0) * length - (rows.length > 1 && !solid ? 1.5 : 0));
                return (
                  <circle
                    key={point.key}
                    cx={50}
                    cy={50}
                    r={radius}
                    fill="none"
                    stroke={color}
                    strokeWidth={solid ? 50 : 15}
                    strokeDasharray={`${drawn} ${length - drawn}`}
                    strokeDashoffset={-from * length}
                    className={cn(onPick && "cursor-pointer hover:opacity-80")}
                    onClick={() => onPick?.(point)}
                  />
                );
              })}
            </svg>
            {!solid && (
              <span className="pointer-events-none absolute inset-0 grid place-items-center px-[22%] text-center text-body-md-semibold text-primary tabular-nums">
                {series.total.text.m0}
              </span>
            )}
          </div>
          <Parts rows={rows} groupedBy={groupedBy} onPick={onPick} />
        </div>
      </div>
    </ChartFigure>
  );
}
