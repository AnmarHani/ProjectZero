// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import { LineChart } from "@plane/blocks/charts/line-chart";
import type { TLineItem } from "@plane/types";
import type { TMeasureKey, TSeries } from "../series";
import { ChartFrame, ChartTooltip, chartData, useLegend, XTick, YTick } from "./parts";

const TICKS = { x: XTick as ComponentType<unknown>, y: YTick as ComponentType<unknown> };
const MARGIN = { top: 8, right: 16, bottom: 0, left: 8 };
/** Beyond this many points the dots crowd the line. */
const MOST_DOTS = 24;

/** Plane's line chart, one line per measure. Time runs from left to right in both languages. */
export function LineBody({ series }: { series: TSeries }) {
  const legend = useLegend();
  const lines: TLineItem<TMeasureKey>[] = series.series.map(({ key, label, color }) => ({
    key,
    label,
    fill: color,
    stroke: color,
    dashedLine: false,
    showDot: series.points.length <= MOST_DOTS,
    smoothCurves: false,
  }));
  return (
    <ChartFrame kind="line" series={series}>
      {() => (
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
            <ChartTooltip active={active} payload={payload} series={series} />
          )}
        />
      )}
    </ChartFrame>
  );
}
