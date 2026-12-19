// SPDX-License-Identifier: AGPL-3.0-only

import type { MouseEvent } from "react";
import { PieChart } from "@plane/blocks/charts/pie-chart";
import type { TPoint, TSeries } from "../series";
import { ChartFrame, pointFromClick, useDirection } from "./parts";

/** Plane's pie chart. Each part is named with its value in the legend, so no colour has to be matched by eye. */
export function PieBody({ series, onPick }: { series: TSeries; onPick?: (point: TPoint) => void }) {
  const direction = useDirection();
  const data = series.points.map((point) => ({
    key: point.key,
    name: `${point.name} · ${point.text.m0}`,
    count: point.m0 ?? 0,
  }));
  const cells = series.points.map((point, index) => ({
    key: point.key,
    fill: point.isOther ? "var(--chart-other)" : `var(--chart-${index + 1})`,
  }));

  const handleClick = (event: MouseEvent<HTMLDivElement>) => {
    if (!onPick) return;
    const chosen =
      pointFromClick(event, ".recharts-pie-sector", ".recharts-pie-sectors", series.points) ??
      pointFromClick(event, ".recharts-legend-item", ".recharts-default-legend", series.points);
    if (chosen) onPick(chosen);
  };

  return (
    <ChartFrame kind="pie" series={series} onPick={onPick}>
      {() => (
        // Keyboard users use the button stops rendered by `ChartFrame`.
        // oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions
        <div className="size-full" onClick={handleClick}>
          <PieChart
            className="size-full"
            data={data}
            dataKey="count"
            cells={cells}
            innerRadius="58%"
            outerRadius="88%"
            paddingAngle={1}
            showLabel={false}
            showTooltip={false}
            margin={{ top: 0, right: 0, bottom: 0, left: 0 }}
            centerLabel={{
              text: series.total.text.m0,
              fill: "var(--text-color-primary)",
              className: "text-body-sm-semibold",
            }}
            legend={{
              layout: "vertical",
              verticalAlign: "middle",
              align: direction === "rtl" ? "left" : "right",
              wrapperStyles: { direction, maxWidth: "50%" },
            }}
          />
        </div>
      )}
    </ChartFrame>
  );
}
