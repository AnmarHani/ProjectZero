// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useRef } from "react";
import type { ComponentType, MouseEvent } from "react";
import { BarChart } from "@plane/blocks/charts/bar-chart";
import type { TBarItem } from "@plane/types";
import type { TMeasureKey, TPoint, TSeries } from "../series";
import { ChartFrame, ChartTooltip, chartData, fitNames, pointFromClick, useLegend, XTick, YTick } from "./parts";

const TICKS = { x: XTick as ComponentType<unknown>, y: YTick as ComponentType<unknown> };
const MARGIN = { top: 8, right: 8, bottom: 0, left: 8 };

/** Plane's bar chart, one bar per measure in each group, side by side. */
export function BarBody({ series, onPick }: { series: TSeries; onPick?: (point: TPoint) => void }) {
  const legend = useLegend();
  const activePoint = useRef<TPoint | null>(null);
  const setActivePoint = useCallback((point: TPoint | null) => {
    activePoint.current = point;
  }, []);

  const bars: TBarItem<TMeasureKey>[] = series.series.map(({ key, label, color }) => ({
    key,
    label,
    fill: color,
    textClassName: "",
    stackId: key,
    showTopBorderRadius: () => true,
    showBottomBorderRadius: () => false,
  }));

  const handleClick = (event: MouseEvent<HTMLDivElement>) => {
    if (!onPick) return;
    const direct = pointFromClick(event, ".recharts-bar-rectangle", ".recharts-bar-rectangles", series.points);
    const chosen = direct ?? activePoint.current;
    if (chosen) onPick(chosen);
  };

  return (
    <ChartFrame kind="bar" series={series} onPick={onPick}>
      {(width) => (
        // Keyboard users use the button stops rendered by `ChartFrame`.
        // oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions
        <div className="size-full" onClick={handleClick}>
          <BarChart
            className="size-full"
            data={chartData(fitNames(series.points, width))}
            bars={bars}
            barSize={series.series.length > 1 ? 16 : 28}
            xAxis={{ key: "tick" }}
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
