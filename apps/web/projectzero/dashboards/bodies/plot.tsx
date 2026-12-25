// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { findLastIndex } from "lodash-es";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { axisOf, everyNth, paths } from "../scale";
import type { TPoint, TSeries } from "../series";
import { ChartFigure, Legend, useWidth, ValuesPopup } from "./parts";

type Props = { series: TSeries; mark: "column" | "line"; onPick?: (point: TPoint) => void };

const BEFORE = "var(--chart-other)";
/** From here on there is no room for a value above each column, and the axis has to be enough. */
const LEAST_FOR_VALUE = 34;

/**
 * Columns, or lines over time, on one axis. Like every plotted axis it runs from left to right in both languages. Each
 * step is a button as high as the chart: it shows its values and opens what is behind them.
 */
export function PlotBody({ series, mark, onPick }: Props) {
  const { t, currentLocale } = useTranslation();
  const [plot, width] = useWidth<HTMLDivElement>();
  const [active, setActive] = useState<number | null>(null);
  const { points } = series;
  const measures = series.series;
  const isWhole =
    measures.every(({ unit }) => !unit) && points.every(({ m0, m1 }) => !((m0 ?? 0) % 1) && !((m1 ?? 0) % 1));
  const { lines, at } = axisOf(
    points.flatMap(({ m0, m1, before }) => [m0, m1, before]),
    isWhole
  );
  const short = new Intl.NumberFormat(currentLocale, { notation: "compact", numberingSystem: "latn" });
  const nth = everyNth(
    points.map((point) => point.short),
    width
  );
  const step = points.length ? width / points.length : 0;
  const hasValues = mark === "column" && measures.length === 1 && step >= LEAST_FOR_VALUE;
  const last = findLastIndex(points, ({ m0 }) => m0 !== null);
  const legend = series.hasBefore
    ? [
        { key: "current", label: t("pz-dashboards:comparison.current"), color: measures[0].color },
        { key: "previous", label: t("pz-dashboards:comparison.previous"), color: BEFORE, isDashed: true },
      ]
    : measures.length > 1
      ? measures
      : [];
  const drawn = [
    ...(series.hasBefore ? [{ key: "before" as const, color: BEFORE, isDashed: true }] : []),
    ...measures.map(({ key, color }) => ({ key, color, isDashed: false })),
  ];

  return (
    <ChartFigure kind={mark === "line" ? "line" : "bar"} series={series}>
      {legend.length > 0 && <Legend items={legend} />}
      <div dir="ltr" className="flex min-h-0 flex-1 gap-2 pt-2.5">
        <div aria-hidden className="relative mb-5 shrink-0 text-caption-sm-regular text-tertiary tabular-nums">
          {/* The widest one gives the column its width. */}
          <span className="invisible">{short.format(lines[lines.length - 1])}</span>
          {lines.map((line) => (
            <span key={line} className="absolute end-0 translate-y-1/2" style={{ bottom: `${at(line) * 100}%` }}>
              {short.format(line)}
            </span>
          ))}
        </div>
        <div ref={plot} className="relative mb-5 min-w-0 flex-1" onPointerLeave={() => setActive(null)}>
          {lines.map((line) => (
            <span
              key={line}
              aria-hidden
              className={cn("absolute inset-x-0 border-t", line === 0 ? "border-strong" : "border-subtle")}
              style={{ bottom: `${at(line) * 100}%` }}
            />
          ))}
          {mark === "line" && (
            <svg
              aria-hidden
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              className="absolute inset-0 size-full overflow-visible"
            >
              {drawn.map(({ key, color, isDashed }) =>
                paths(points.map((point) => (point[key] === null ? null : at(point[key])))).map((path) => (
                  <g key={`${key}${path}`}>
                    {!isDashed && measures.length === 1 && (
                      <path
                        d={`${path}V${100 - at(0) * 100}H${path.slice(1).split(" ")[0]}Z`}
                        fill={color}
                        fillOpacity={0.1}
                      />
                    )}
                    <path
                      d={path}
                      fill="none"
                      stroke={color}
                      strokeWidth={2}
                      strokeLinejoin="round"
                      strokeLinecap="round"
                      strokeDasharray={isDashed ? "4 4" : undefined}
                      vectorEffect="non-scaling-stroke"
                    />
                  </g>
                ))
              )}
            </svg>
          )}
          <div role="group" aria-label={t("pz-dashboards:card.chart_items")} className="absolute inset-0 flex">
            {points.map((point, index) => (
              <button
                key={point.key}
                type="button"
                aria-disabled={!onPick}
                aria-label={`${point.name}: ${measures.map(({ key }) => point.text[key]).join(", ")}`}
                className={cn(
                  "relative h-full min-w-0 flex-1 outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset",
                  onPick ? "cursor-pointer" : "cursor-default",
                  active === index && mark === "column" && "bg-layer-transparent-hover"
                )}
                onClick={() => onPick?.(point)}
                onPointerEnter={() => setActive(index)}
                onFocus={() => setActive(index)}
                onBlur={() => setActive(null)}
              >
                {active === index && mark === "line" && (
                  <span className="absolute inset-0 mx-auto w-0 border-s border-strong" />
                )}
                {mark === "column" ? (
                  <Columns point={point} series={series} at={at} hasValue={hasValues} />
                ) : (
                  measures.map(({ key, color }) => {
                    const value = point[key];
                    if (value === null || (active !== index && index !== last)) return null;
                    return (
                      <span
                        key={key}
                        className="absolute inset-x-0 mx-auto size-2.5 translate-y-1/2 rounded-full border-2 border-(--bg-surface-1)"
                        style={{ bottom: `${at(value) * 100}%`, backgroundColor: color }}
                      />
                    );
                  })
                )}
              </button>
            ))}
          </div>
          {active !== null && points[active] && (
            <div
              className="pointer-events-none absolute -top-2 z-10"
              style={
                active < points.length / 2
                  ? { left: `calc(${((active + 1) / points.length) * 100}% + 4px)` }
                  : { right: `calc(${(1 - active / points.length) * 100}% + 4px)` }
              }
            >
              <ValuesPopup point={points[active]} series={series} />
            </div>
          )}
          <div aria-hidden className="absolute inset-x-0 top-full flex pt-1 text-caption-sm-regular text-tertiary">
            {points.map((point, index) => (
              <span
                key={point.key}
                className={cn(
                  "flex min-w-0 flex-1",
                  // A name wider than its step would be cut at the edge of the widget.
                  nth > 1 && index === points.length - 1 ? "justify-end" : "justify-center"
                )}
              >
                {/* Counted from the end, so that the newest step always has its name. */}
                {(points.length - 1 - index) % nth === 0 && <bdi className="whitespace-nowrap">{point.short}</bdi>}
              </span>
            ))}
          </div>
        </div>
      </div>
    </ChartFigure>
  );
}

function Columns({
  point,
  series,
  at,
  hasValue,
}: {
  point: TPoint;
  series: TSeries;
  at: (value: number) => number;
  hasValue: boolean;
}) {
  const zero = at(0);
  const before = series.hasBefore && point.before !== null ? at(point.before) : null;
  return (
    <span className="absolute inset-0 flex justify-center gap-0.5 px-[12%]">
      {series.series.map(({ key, color }) => {
        const value = point[key];
        const end = value === null ? zero : at(value);
        return (
          <span key={key} className="relative h-full max-w-6 min-w-1 flex-1">
            <span
              className={cn("absolute inset-x-0", (value ?? 0) < 0 ? "rounded-b-sm" : "rounded-t-sm")}
              style={{
                bottom: `${Math.min(zero, end) * 100}%`,
                height: `${Math.abs(end - zero) * 100}%`,
                backgroundColor: series.series.length === 1 ? (point.color ?? color) : color,
              }}
            />
            {hasValue && !!value && (
              <span
                className="absolute inset-x-0 flex justify-center pb-0.5 text-caption-sm-medium whitespace-nowrap text-secondary tabular-nums"
                style={{ bottom: `${Math.max(zero, end, before ?? 0) * 100}%` }}
              >
                {new Intl.NumberFormat("en", { notation: "compact" }).format(value)}
              </span>
            )}
          </span>
        );
      })}
      {before !== null && (
        <span
          className="absolute inset-x-0 mx-auto w-9 max-w-full translate-y-1/2 border-t-2 border-dashed"
          style={{ bottom: `${before * 100}%`, borderColor: BEFORE }}
        />
      )}
    </span>
  );
}
