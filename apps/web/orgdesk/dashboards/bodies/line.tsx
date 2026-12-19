// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useRef } from "react";
import type { ComponentType, MouseEvent } from "react";
import { LineChart } from "@plane/blocks/charts/line-chart";
import type { TLineItem } from "@plane/types";
import type { TMeasureKey, TPoint, TSeries } from "../series";
import { ChartFrame, ChartTooltip, chartData, pointFromClick, useLegend, XTick, YTick } from "./parts";

const TICKS = { x: XTick as ComponentType<unknown>, y: YTick as ComponentType<unknown> };
const MARGIN = { top: 8, right: 16, bottom: 0, left: 8 };
/** Beyond this many points the dots crowd the line. */
const MOST_DOTS = 24;

/** Plane's line chart, one line per measure. Time runs from left to right in both languages. */
export function LineBody({ series, onPick }: { series: TSeries; onPick?: (point: TPoint) => void }) {
  const legend = useLegend();
  const activePoint = useRef<TPoint | null>(null);
  const setActivePoint = useCallback((point: TPoint | null) => {
    activePoint.current = point;
  }, []);

  const lines: TLineItem<TMeasureKey>[] = series.series.map(({ key, label, color }) => ({
    key,
    label,
    fill: color,
    stroke: color,
    dashedLine: false,
    showDot: series.points.length <= MOST_DOTS,
    smoothCurves: false,
  }));

  const handleClick = (event: MouseEvent<HTMLDivElement>) => {
    if (!onPick) return;
    const direct = pointFromClick(event, ".recharts-line-dot", ".recharts-line-dots", series.points);
    const chosen = direct ?? activePoint.current;
    if (chosen) onPick(chosen);
  };

  return (
    <ChartFrame kind="line" series={series} onPick={onPick}>
      {() => (
        // Keyboard users use the button stops rendered by `ChartFrame`.
        // oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions
        <div className="size-full" onClick={handleClick}>
          <LineChart
            className="size-full"
            data={chartData(series.points)}
            lines={lines}
            xAxis={{ key: "name" }}
            yAxis={{ key: "m0", allowDecimals: true }}
            tickCount={{ y: 5 }}
            customTicks={TICKS}
            margin={MARGIN}
            legend={series.series.length > 1 ? legend : undefined}
            customTooltipContent={({ active, payload }) => (
              <ChartTooltip active={active} payload={payload} series={series} onActivePoint={setActivePoint} />
            )}
          />
        </div>
      )}
    </ChartFrame>
  );
}
