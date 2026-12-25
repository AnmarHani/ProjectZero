// SPDX-License-Identifier: AGPL-3.0-only

/* oxlint-disable react/no-array-index-key -- drawn once into a PDF and never reordered, so a place in the list is its identity */

import { Circle, Line, Path, Polyline, StyleSheet, Svg, View } from "@react-pdf/renderer";
import type { Body, CalloutBody, ChartBody, FactsBody, PieBody, Report, TableBody, TimelineBody } from "./model";
import { palette, tint } from "./palette";
import { Words } from "./words";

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
  lane: { height: 16, flexGrow: 1, flexBasis: 0, position: "relative" },
  span: { position: "absolute", top: 4, height: 8, borderRadius: 4 },
  today: { position: "absolute", top: 0, width: 1, height: 16, backgroundColor: "#1F2328" },
  month: { position: "absolute", top: 0, width: 0.5, height: 16, backgroundColor: LINE },
  diamond: { position: "absolute", top: 3, marginLeft: -5 },
  factLabel: { color: MUTED, fontSize: 8, marginBottom: 2 },
  factValue: { fontSize: 14, fontWeight: 600 },
  callout: { borderRadius: 4, padding: 10 },
  calloutLabel: { fontSize: 13, fontWeight: 600 },
  scale: { color: MUTED, fontSize: 8 },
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
          <Words style={[styles.bigNumber, { color: report.brand.color }]}>{body.value}</Words>
          {body.change ? <Words style={{ marginTop: 2 }}>{body.change}</Words> : null}
          {body.caption ? <Words style={styles.caption}>{body.caption}</Words> : null}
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
    case "timeline":
      return <Timeline body={body} report={report} />;
    case "text":
      return (
        <View>
          {body.paragraphs.map((paragraph, index) => (
            <Words key={index} style={styles.paragraph}>
              {paragraph}
            </Words>
          ))}
        </View>
      );
    case "message":
      return <Words style={styles.message}>{body.text}</Words>;
    case "facts":
      return <Facts body={body} report={report} />;
    case "callout":
      return <Callout body={body} report={report} />;
  }
}

const row = (report: Report) => (report.direction === "rtl" ? ("row-reverse" as const) : ("row" as const));
const after = (report: Report) => (report.direction === "rtl" ? "marginRight" : "marginLeft");
const before = (report: Report) => (report.direction === "rtl" ? "marginLeft" : "marginRight");

function Facts({ body, report }: { body: FactsBody; report: Report }) {
  return (
    <View style={{ flexDirection: row(report) }}>
      {body.facts.map((fact, index) => (
        <View key={index} style={{ flexGrow: 1, flexBasis: 0, [before(report)]: 8 }}>
          <Words style={styles.factLabel}>{fact.label}</Words>
          <Words style={styles.factValue}>{fact.value}</Words>
        </View>
      ))}
    </View>
  );
}

function Callout({ body, report }: { body: CalloutBody; report: Report }) {
  const color = body.color ?? "#1F2328";
  return (
    <View style={[styles.callout, { backgroundColor: tint(color, 0.92) }]}>
      <Words style={[styles.calloutLabel, { color }]}>{body.label}</Words>
      {body.paragraphs.map((paragraph, index) => (
        <Words key={index} style={{ marginTop: 4, textAlign: report.direction === "rtl" ? "right" : "left" }}>
          {paragraph}
        </Words>
      ))}
    </View>
  );
}

function Progress({ ratio, value, report }: { ratio: number; value: string; report: Report }) {
  return (
    <View style={[styles.bar, { flexDirection: row(report) }]}>
      <Meter ratio={ratio} color={report.brand.color} report={report} />
      <Words style={[styles.barText, { [after(report)]: 6 }]}>{value}</Words>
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
          <Words style={{ [after(report)]: 3 }}>{label}</Words>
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
          <Words style={styles.groupLabel}>{group.label}</Words>
          {group.values.map((value, at) => (
            <View key={at} style={[styles.bar, { flexDirection: row(report) }]}>
              <Meter
                ratio={highest > 0 ? value / highest : 0}
                color={(several ? colors[at] : group.color) ?? report.brand.color}
                report={report}
              />
              <Words style={[styles.barText, { [after(report)]: 6 }]}>
                {several ? `${body.series[at]?.label ?? ""} ${group.texts[at] ?? ""}` : group.texts[at]}
              </Words>
            </View>
          ))}
        </View>
      ))}
    </View>
  );
}

const CHART_HEIGHT = 110;

/** Lines over the groups, from left to right as time runs, with the numbers in a table under them. */
function Lines({ body, report, width }: { body: ChartBody; report: Report; width: number }) {
  const colors = palette(report.brand.color, body.series.length);
  const values = body.groups.flatMap((group) => group.values);
  const highest = Math.max(0, ...values);
  const lowest = Math.min(0, ...values);
  const span = highest - lowest || 1;
  const steps = Math.max(1, body.groups.length - 1);
  const x = (index: number) => (body.groups.length === 1 ? width / 2 : 4 + ((width - 8) * index) / steps);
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
            { label: "", align: "start", width: 1 },
            ...body.series.map((series) => ({ label: series.label, align: "end" as const, width: 1 })),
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
  const own = palette(report.brand.color, body.slices.length);
  const colors = body.slices.map((slice, index) => slice.color ?? own[index]);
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
            <Words style={{ [after(report)]: 4, flexGrow: 1, flexBasis: 0 }}>{slice.label}</Words>
            <Words style={{ [after(report)]: 4 }}>{slice.text}</Words>
          </View>
        ))}
      </View>
    </View>
  );
}

const percent = (place: number) => `${place * 100}%`;

/** One row for each project or task. The full part of its bar is what is done. Time runs from left to right, also in
 * Arabic, as on every screen; only the side of the names changes. */
function Timeline({ body, report }: { body: TimelineBody; report: Report }) {
  const color = report.brand.color;
  const side = report.direction === "rtl" ? "right" : "left";
  const today = body.today;
  return (
    <View>
      <View fixed style={{ flexDirection: row(report), marginBottom: 4 }}>
        <View style={{ width: "34%", [before(report)]: 6 }} />
        {body.ticks.length > 0 ? (
          <View style={[styles.lane, { height: 12 }]}>
            {body.ticks.map((tick, index) => (
              <Words key={index} style={[styles.scale, { position: "absolute", left: percent(tick.at) }]}>
                {tick.label}
              </Words>
            ))}
          </View>
        ) : (
          <View style={{ flexGrow: 1, flexDirection: "row", justifyContent: "space-between" }}>
            <Words style={styles.scale}>{body.from}</Words>
            {today ? <Words style={styles.scale}>{today.label}</Words> : null}
            <Words style={styles.scale}>{body.to}</Words>
          </View>
        )}
      </View>
      {body.bars.map((bar, index) => (
        <View key={index} wrap={false} style={[styles.bar, { flexDirection: row(report), minHeight: 20 }]}>
          <View style={{ width: "34%", [before(report)]: 6 }}>
            <Words style={{ textAlign: side }}>{bar.label}</Words>
            <Words style={[styles.scale, { textAlign: side }]}>{bar.text}</Words>
          </View>
          <View style={styles.lane}>
            {body.ticks.map((tick, at) => (
              <View key={at} style={[styles.month, { left: percent(tick.at) }]} />
            ))}
            {bar.milestone ? (
              <Svg style={[styles.diamond, { left: percent(bar.end) }]} width={10} height={10} viewBox="0 0 10 10">
                <Path
                  d="M 5 0 L 10 5 L 5 10 L 0 5 Z"
                  fill={bar.done >= 1 ? color : "#FFFFFF"}
                  stroke={color}
                  strokeWidth={1.2}
                />
              </Svg>
            ) : (
              <View
                style={[
                  styles.span,
                  { left: percent(bar.start), width: percent(bar.end - bar.start), backgroundColor: tint(color, 0.7) },
                  { flexDirection: "row" },
                ]}
              >
                <View style={[styles.fill, { width: percent(bar.done), backgroundColor: color }]} />
              </View>
            )}
            {today ? <View style={[styles.today, { left: percent(today.at) }]} /> : null}
          </View>
        </View>
      ))}
    </View>
  );
}

function Table({ body, report }: { body: TableBody; report: Report }) {
  const rtl = report.direction === "rtl";
  const side = (align: "start" | "end") => ((align === "start") !== rtl ? ("left" as const) : ("right" as const));
  return (
    <View>
      {/* Again at the top of each page that the table goes on to. */}
      <View fixed style={{ flexDirection: row(report), borderBottomWidth: 1, borderBottomColor: report.brand.color }}>
        {body.columns.map((column, index) => (
          <Words
            key={index}
            style={[styles.cell, styles.headerCell, { flexGrow: column.width, textAlign: side(column.align) }]}
          >
            {column.label}
          </Words>
        ))}
      </View>
      {body.rows.map((cells, at) => (
        <View
          key={at}
          wrap={false}
          style={{ flexDirection: row(report), borderBottomWidth: 0.5, borderBottomColor: LINE }}
        >
          {cells.map((cell, index) => (
            <Words
              key={index}
              style={[
                styles.cell,
                { flexGrow: body.columns[index]?.width ?? 1, textAlign: side(body.columns[index]?.align ?? "start") },
              ]}
            >
              {cell}
            </Words>
          ))}
        </View>
      ))}
      {body.more ? <Words style={styles.more}>{body.more}</Words> : null}
    </View>
  );
}
