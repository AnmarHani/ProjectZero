// SPDX-License-Identifier: AGPL-3.0-only

/* oxlint-disable react/no-array-index-key -- drawn once into a PDF and never reordered, so a place in the list is its identity */

import { Circle, Image, Line, Page, Path, StyleSheet, Svg, View } from "@react-pdf/renderer";
import { families } from "./fonts";
import type { Cover, Report } from "./model";
import { onColor } from "./palette";
import { Words } from "./words";

const INK = "#1F2328";
const MUTED = "#59636E";
const MARGIN = 48;

const styles = StyleSheet.create({
  page: { color: INK, fontSize: 10, paddingTop: MARGIN, justifyContent: "space-between" },
  top: { paddingHorizontal: MARGIN, alignItems: "center", justifyContent: "space-between" },
  side: { alignItems: "center" },
  logo: { height: 30, maxWidth: 170, objectFit: "contain" },
  name: { fontSize: 13, fontWeight: 600 },
  middle: { paddingHorizontal: MARGIN },
  kind: { fontSize: 13, fontWeight: 600, marginBottom: 8 },
  title: { fontSize: 34, fontWeight: 600, lineHeight: 1.2 },
  for: { fontSize: 14, color: MUTED, marginTop: 10 },
  band: { paddingHorizontal: MARGIN, paddingTop: 26, paddingBottom: 30 },
  fact: { flexGrow: 1, flexBasis: 0 },
  factLabel: { fontSize: 8, marginBottom: 3 },
  factValue: { fontSize: 11, fontWeight: 600 },
  ends: { flexDirection: "row", justifyContent: "space-between", fontSize: 8, marginTop: 4 },
});

const WIDTHS = { A4: [595.28, 841.89], LETTER: [612, 792] } as const;

/**
 * The first page: whose report it is and for whom, what it is about, and in the colour of the organization the way of
 * the project itself, with its milestones and the day of the report on it.
 */
export function CoverPage({ cover, report }: { cover: Cover; report: Report }) {
  const rtl = report.direction === "rtl";
  const row = rtl ? ("row-reverse" as const) : ("row" as const);
  const align = rtl ? ("right" as const) : ("left" as const);
  const [short, long] = WIDTHS[report.page.size];
  const width = (report.page.orientation === "landscape" ? long : short) - 2 * MARGIN;
  const { brand } = report;
  const on = onColor(brand.color);
  return (
    <Page
      size={report.page.size}
      orientation={report.page.orientation}
      style={[styles.page, { fontFamily: families(report.locale) as unknown as string, textAlign: align }]}
    >
      <View style={[styles.top, { flexDirection: row }]}>
        <View style={[styles.side, { flexDirection: row }]}>
          {brand.logo ? <Image src={brand.logo} style={styles.logo} /> : null}
          <Words style={[styles.name, { [rtl ? "marginRight" : "marginLeft"]: brand.logo ? 10 : 0 }]}>
            {brand.name}
          </Words>
        </View>
        {cover.client_logo ? <Image src={cover.client_logo} style={styles.logo} /> : null}
      </View>

      <View style={styles.middle}>
        <Words style={[styles.kind, { color: brand.color }]}>{cover.kind}</Words>
        <Words style={styles.title}>{report.title}</Words>
        {cover.for ? <Words style={styles.for}>{cover.for}</Words> : null}
      </View>

      <View style={[styles.band, { backgroundColor: brand.color, color: on }]}>
        {cover.path ? <Way path={cover.path} width={width} color={brand.color} on={on} /> : null}
        <View style={{ flexDirection: row, marginTop: cover.path ? 24 : 0 }}>
          {cover.lines.map((line, index) => (
            <View key={index} style={[styles.fact, { [rtl ? "marginLeft" : "marginRight"]: 12 }]}>
              <Words style={styles.factLabel}>{line.label}</Words>
              <Words style={styles.factValue}>{line.value}</Words>
            </View>
          ))}
        </View>
      </View>
    </Page>
  );
}

type WayProps = { path: NonNullable<Cover["path"]>; width: number; color: string; on: string };

/** From the first day to the last, from left to right in every language. The way until today is strong. */
function Way({ path, width, color, on }: WayProps) {
  // Half a milestone fits on each side of the line, with its outline.
  const at = (share: number) => 9 + (width - 18) * share;
  return (
    <View>
      <Svg width={width} height={22} viewBox={`0 0 ${width} 22`}>
        <Line x1={at(0)} y1={11} x2={at(1)} y2={11} stroke={on} strokeWidth={1} strokeDasharray="2,3" />
        <Line x1={at(0)} y1={11} x2={at(path.today ?? 0)} y2={11} stroke={on} strokeWidth={3} />
        <Circle cx={at(0)} cy={11} r={3} fill={on} />
        <Circle cx={at(1)} cy={11} r={3} fill={on} />
        {path.stops.map((stop, index) => (
          <Path
            key={index}
            d={`M ${at(stop.at)} 4 l 7 7 l -7 7 l -7 -7 Z`}
            fill={stop.done ? on : color}
            stroke={on}
            strokeWidth={1.5}
          />
        ))}
        {path.today === null ? null : (
          <Line x1={at(path.today)} y1={0} x2={at(path.today)} y2={22} stroke={on} strokeWidth={1.5} />
        )}
      </Svg>
      <View style={styles.ends}>
        <Words>{path.from}</Words>
        <Words>{path.to}</Words>
      </View>
    </View>
  );
}
