// SPDX-License-Identifier: AGPL-3.0-only

import { PieChart } from "@plane/blocks/charts/pie-chart";
import type { TSeries } from "../series";
import { ChartFrame, useDirection } from "./parts";

/** Plane's pie chart. Each part is named with its value in the legend, so no colour has to be matched by eye. */
export function PieBody({ series }: { series: TSeries }) {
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
  return (
    <ChartFrame kind="pie" series={series}>
      {() => (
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
      )}
    </ChartFrame>
  );
}
