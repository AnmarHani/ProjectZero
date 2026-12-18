// SPDX-License-Identifier: AGPL-3.0-only

/* oxlint-disable react/no-array-index-key -- drawn once into a PDF and never reordered, so a place in the list is its identity */

import { Circle, Line, Path, Polyline, StyleSheet, Svg, Text, View } from "@react-pdf/renderer";
import type { Body, ChartBody, PieBody, Report, TableBody } from "./model";
import { palette, tint } from "./palette";

const MUTED = "#59636E";
const LINE = "#D1D9E0";

const styles = StyleSheet.create({
  bigNumber: { fontSize: 24, fontWeight: 600 },
  caption: { color: MUTED, marginTop: 2 },
  track: { height: 8, borderRadius: 4, flexGrow: 1 },
  fill: { height: 8, borderRadius: 4 },
  groupLabel: { marginTop: 4, marginBottom: 1 },
  bar: { alignItems: "center", marginBottom: 2 },
  barText: { fontSize: 8, width: 64 },
  legend: { flexWrap: "wrap", marginBottom: 4 },
  legendItem: { alignItems: "center", marginBottom: 2 },
  swatch: { width: 8, height: 8, borderRadius: 2 },
  cell: { paddingVertical: 2, paddingHorizontal: 3, flexGrow: 1, flexBasis: 0 },
  headerCell: { fontWeight: 600 },
  more: { color: MUTED, marginTop: 4 },
  paragraph: { marginBottom: 4 },
  message: { color: MUTED, padding: 6, borderRadius: 3, backgroundColor: "#F6F8FA" },
});

type Props = { body: Body; report: Report; width: number };

/** The inside of a widget. Every number is written out, so nothing depends on colour alone. */
export function BodyView({ body, report, width }: Props) {
  switch (body.kind) {
    case "number":
      return (
        <View>
          <Text style={[styles.bigNumber, { color: report.brand.color }]}>{body.value}</Text>
          {body.caption ? <Text style={styles.caption}>{body.caption}</Text> : null}
        </View>
      );
    case "progress":
      return <Progress ratio={body.ratio} value={body.value} report={report} />;
    case "bar":
      return <Bars body={body} report={report} />;
    case "line":
      return <Lines body={body} report={report} width={width} />;
    case "pie":
      return <Pie body={body} report={report} width={width} />;
    case "table":
      return <Table body={body} report={report} />;
    case "text":
      return (
        <View>
          {body.paragraphs.map((paragraph, index) => (
            <Text key={index} style={styles.paragraph}>
              {paragraph}
            </Text>
          ))}
        </View>
      );
    case "message":
      return <Text style={styles.message}>{body.text}</Text>;
  }
}

const row = (report: Report) => (report.direction === "rtl" ? ("row-reverse" as const) : ("row" as const));
const after = (report: Report) => (report.direction === "rtl" ? "marginRight" : "marginLeft");
const before = (report: Report) => (report.direction === "rtl" ? "marginLeft" : "marginRight");

function Progress({ ratio, value, report }: { ratio: number; value: string; report: Report }) {
  return (
    <View style={[styles.bar, { flexDirection: row(report) }]}>
      <Meter ratio={ratio} color={report.brand.color} report={report} />
      <Text style={[styles.barText, { [after(report)]: 6 }]}>{value}</Text>
    </View>
  );
}

/** A bar that grows from the start side: the left, or the right in Arabic. */
function Meter({ ratio, color, report }: { ratio: number; color: string; report: Report }) {
  return (
    <View style={[styles.track, { backgroundColor: tint(color, 0.85), flexDirection: row(report) }]}>
      <View style={[styles.fill, { width: `${Math.max(0, Math.min(1, ratio)) * 100}%`, backgroundColor: color }]} />
    </View>
  );
}

function Legend({ labels, colors, report }: { labels: string[]; colors: string[]; report: Report }) {
  return (
    <View style={[styles.legend, { flexDirection: row(report) }]}>
      {labels.map((label, index) => (
        <View key={index} style={[styles.legendItem, { flexDirection: row(report), [before(report)]: 10 }]}>
          <View style={[styles.swatch, { backgroundColor: colors[index] }]} />
          <Text style={{ [after(report)]: 3 }}>{label}</Text>
        </View>
      ))}
    </View>
  );
}

function Bars({ body, report }: { body: ChartBody; report: Report }) {
  const colors = palette(report.brand.color, body.series.length);
  const highest = Math.max(0, ...body.groups.flatMap((group) => group.values));
  const several = body.series.length > 1;
  return (
    <View>
      {several ? <Legend labels={body.series.map((series) => series.label)} colors={colors} report={report} /> : null}
      {body.groups.map((group, index) => (
        <View key={index} wrap={false}>
          <Text style={styles.groupLabel}>{group.label}</Text>
          {group.values.map((value, at) => (
            <View key={at} style={[styles.bar, { flexDirection: row(report) }]}>
              <Meter
                ratio={highest > 0 ? value / highest : 0}
                color={colors[at] ?? report.brand.color}
                report={report}
              />
              <Text style={[styles.barText, { [after(report)]: 6 }]}>
                {several ? `${body.series[at]?.label ?? ""} ${group.texts[at] ?? ""}` : group.texts[at]}
              </Text>
            </View>
          ))}
        </View>
      ))}
    </View>
  );
}

const CHART_HEIGHT = 110;

/** Lines over the groups, from the start side, with the numbers in a table under them. */
function Lines({ body, report, width }: { body: ChartBody; report: Report; width: number }) {
  const colors = palette(report.brand.color, body.series.length);
  const values = body.groups.flatMap((group) => group.values);
  const highest = Math.max(0, ...values);
  const lowest = Math.min(0, ...values);
  const span = highest - lowest || 1;
  const steps = Math.max(1, body.groups.length - 1);
  const rtl = report.direction === "rtl";
  const x = (index: number) => {
    const along = body.groups.length === 1 ? width / 2 : 4 + ((width - 8) * index) / steps;
    return rtl ? width - along : along;
  };
  const y = (value: number) => 4 + (CHART_HEIGHT - 8) * (1 - (value - lowest) / span);
  return (
    <View>
      <Legend labels={body.series.map((series) => series.label)} colors={colors} report={report} />
      <Svg width={width} height={CHART_HEIGHT} viewBox={`0 0 ${width} ${CHART_HEIGHT}`}>
        <Line x1={0} y1={y(0)} x2={width} y2={y(0)} stroke={LINE} strokeWidth={1} />
        {body.series.map((_, at) => (
          <Polyline
            key={at}
            points={body.groups.map((group, index) => `${x(index)},${y(group.values[at] ?? 0)}`).join(" ")}
            stroke={colors[at]}
            strokeWidth={1.5}
            fill="none"
            strokeDasharray={at % 2 === 1 ? "4,2" : undefined}
          />
        ))}
        {body.series.flatMap((_, at) =>
          body.groups.map((group, index) => (
            <Circle key={`${at}-${index}`} cx={x(index)} cy={y(group.values[at] ?? 0)} r={2} fill={colors[at]} />
          ))
        )}
      </Svg>
      <Table
        body={{
          kind: "table",
          columns: [
            { label: "", align: "start" },
            ...body.series.map((series) => ({ label: series.label, align: "end" as const })),
          ],
          rows: body.groups.map((group) => [group.label, ...group.texts]),
          more: null,
        }}
        report={report}
      />
    </View>
  );
}

function Pie({ body, report, width }: { body: PieBody; report: Report; width: number }) {
  const colors = palette(report.brand.color, body.slices.length);
  const total = body.slices.reduce((sum, slice) => sum + slice.value, 0);
  const size = Math.min(110, width * 0.4);
  const radius = size / 2;
  let angle = -Math.PI / 2;
  const paths = body.slices.map((slice, index) => {
    const share = total > 0 ? slice.value / total : 0;
    const start = angle;
    angle += share * 2 * Math.PI;
    if (share >= 0.9999) return <Circle key={index} cx={radius} cy={radius} r={radius} fill={colors[index]} />;
    if (share <= 0) return null;
    const [x1, y1] = [radius + radius * Math.cos(start), radius + radius * Math.sin(start)];
    const [x2, y2] = [radius + radius * Math.cos(angle), radius + radius * Math.sin(angle)];
    const large = share > 0.5 ? 1 : 0;
    return (
      <Path
        key={index}
        d={`M ${radius} ${radius} L ${x1} ${y1} A ${radius} ${radius} 0 ${large} 1 ${x2} ${y2} Z`}
        fill={colors[index]}
        stroke="#FFFFFF"
        strokeWidth={1}
      />
    );
  });
  return (
    <View style={{ flexDirection: row(report), alignItems: "center" }}>
      <Svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {paths}
      </Svg>
      <View style={{ [after(report)]: 10, flexGrow: 1, flexBasis: 0 }}>
        {body.slices.map((slice, index) => (
          <View key={index} style={[styles.legendItem, { flexDirection: row(report) }]}>
            <View style={[styles.swatch, { backgroundColor: colors[index] }]} />
            <Text style={{ [after(report)]: 4, flexGrow: 1, flexBasis: 0 }}>{slice.label}</Text>
            <Text style={{ [after(report)]: 4 }}>{slice.text}</Text>
          </View>
        ))}
      </View>
    </View>
  );
}

function Table({ body, report }: { body: TableBody; report: Report }) {
  const rtl = report.direction === "rtl";
  const side = (align: "start" | "end") => ((align === "start") !== rtl ? ("left" as const) : ("right" as const));
  return (
    <View>
      <View style={{ flexDirection: row(report), borderBottomWidth: 1, borderBottomColor: report.brand.color }}>
        {body.columns.map((column, index) => (
          <Text key={index} style={[styles.cell, styles.headerCell, { textAlign: side(column.align) }]}>
            {column.label}
          </Text>
        ))}
      </View>
      {body.rows.map((cells, at) => (
        <View
          key={at}
          wrap={false}
          style={{ flexDirection: row(report), borderBottomWidth: 0.5, borderBottomColor: LINE }}
        >
          {cells.map((cell, index) => (
            <Text key={index} style={[styles.cell, { textAlign: side(body.columns[index]?.align ?? "start") }]}>
              {cell}
            </Text>
          ))}
        </View>
      ))}
      {body.more ? <Text style={styles.more}>{body.more}</Text> : null}
    </View>
  );
}
