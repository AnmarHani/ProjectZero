// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import { BarChart } from "@plane/blocks/charts/bar-chart";
import type { TBarItem } from "@plane/types";
import type { TMeasureKey, TSeries } from "../series";
import { ChartFrame, ChartTooltip, chartData, fitNames, useLegend, XTick, YTick } from "./parts";

const TICKS = { x: XTick as ComponentType<unknown>, y: YTick as ComponentType<unknown> };
const MARGIN = { top: 8, right: 8, bottom: 0, left: 8 };

/** Plane's bar chart, one bar per measure in each group, side by side. */
export function BarBody({ series }: { series: TSeries }) {
  const legend = useLegend();
  const bars: TBarItem<TMeasureKey>[] = series.series.map(({ key, label, color }) => ({
    key,
    label,
    fill: color,
    textClassName: "",
    stackId: key,
    showTopBorderRadius: () => true,
    showBottomBorderRadius: () => false,
  }));
  return (
    <ChartFrame kind="bar" series={series}>
      {(width) => (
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
            <ChartTooltip active={active} payload={payload} series={series} />
          )}
        />
      )}
    </ChartFrame>
  );
}
