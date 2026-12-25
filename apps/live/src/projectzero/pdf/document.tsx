// SPDX-License-Identifier: AGPL-3.0-only

/* oxlint-disable react/no-array-index-key -- drawn once into a PDF and never reordered, so a place in the list is its identity */

import { Document, Image, Page, StyleSheet, View } from "@react-pdf/renderer";
import { BodyView } from "./bodies";
import { CoverPage } from "./cover";
import { families } from "./fonts";
import type { Band, Report, Widget } from "./model";
import { tint } from "./palette";
import { Direction, Words } from "./words";

export const INK = "#1F2328";
export const MUTED = "#59636E";
export const LINE = "#D1D9E0";

const styles = StyleSheet.create({
  page: { paddingTop: 28, paddingBottom: 40, paddingHorizontal: 32, fontSize: 9, color: INK },
  header: { alignItems: "center", marginBottom: 14, paddingBottom: 8, borderBottomWidth: 2 },
  logo: { height: 22, maxWidth: 120, objectFit: "contain" },
  brand: { fontSize: 10, fontWeight: 600 },
  // A line height on the page would be passed to the footer, which then is not drawn (react-pdf 4.8).
  title: { fontSize: 18, fontWeight: 600, marginBottom: 4 },
  subtitle: { fontSize: 11, color: MUTED, marginBottom: 6 },
  meta: { flexWrap: "wrap", marginBottom: 2 },
  metaLabel: { color: MUTED },
  notes: { marginTop: 4, marginBottom: 8, padding: 6, borderRadius: 3 },
  band: { marginTop: 10 },
  widget: { borderWidth: 1, borderColor: LINE, borderRadius: 4, padding: 8 },
  widgetTitle: { fontSize: 10, fontWeight: 600 },
  widgetNote: { fontSize: 8, color: MUTED, marginTop: 1 },
  widgetBody: { marginTop: 6 },
  heading: { fontSize: 14, fontWeight: 600, marginTop: 22, marginBottom: 2 },
  plainTitle: { fontSize: 11, fontWeight: 600, marginTop: 4 },
  running: { flexGrow: 1, flexBasis: 0, color: MUTED },
  footer: { position: "absolute", bottom: 18, left: 32, right: 32, fontSize: 8, color: MUTED },
});

const GAP = 8;
const MARGIN = 32;
const WIDGET_PADDING = 8;
// About as many table rows as fit on the shortest page beside the title of their widget.
/** About how many lines of a widget's body fit for sure on a page beside the header, title and footer. */
const LINES_BESIDE_OTHERS = 18;
/** Points that must be left under a heading, or it moves to the next page with what belongs to it. */
const ROOM_AFTER_A_HEADING = 90;
/** A rough count of characters on one line of a narrow widget, to guess how tall a text gets. */
const CHARACTERS_ON_A_LINE = 50;
const PAGE_SIZES = { A4: [595.28, 841.89], LETTER: [612, 792] } as const;

/** The PDF of a report: the header on every page, the title once, then each band of widgets side by side. */
export function ReportDocument({ report }: { report: Report }) {
  const rtl = report.direction === "rtl";
  const row = rtl ? ("row-reverse" as const) : ("row" as const);
  const align = rtl ? ("right" as const) : ("left" as const);
  return (
    <Document title={report.title} author={report.brand.name} language={report.locale}>
      <Direction.Provider value={report.direction}>
        {report.cover ? <CoverPage cover={report.cover} report={report} /> : null}
        <Page
          size={report.page.size}
          orientation={report.page.orientation}
          style={[styles.page, { fontFamily: families(report.locale) as unknown as string, textAlign: align }]}
        >
          <View fixed style={[styles.header, { flexDirection: row, borderBottomColor: report.brand.color }]}>
            {report.brand.logo ? <Image src={report.brand.logo} style={styles.logo} /> : null}
            <Words style={[styles.brand, { [rtl ? "marginRight" : "marginLeft"]: report.brand.logo ? 8 : 0 }]}>
              {report.brand.name}
            </Words>
            {report.running ? (
              <Words style={[styles.running, { textAlign: rtl ? "left" : "right" }]}>{report.running}</Words>
            ) : null}
          </View>

          {report.cover ? null : <Words style={styles.title}>{report.title}</Words>}
          {report.subtitle ? <Words style={styles.subtitle}>{report.subtitle}</Words> : null}
          {report.meta.map((line, index) => (
            <View key={index} style={[styles.meta, { flexDirection: row }]}>
              <Words style={styles.metaLabel}>{line.label}</Words>
              <Words> </Words>
              <Words>{line.value}</Words>
            </View>
          ))}
          {report.notes.length > 0 ? (
            <View style={[styles.notes, { backgroundColor: tint(report.brand.color, 0.9) }]}>
              {report.notes.map((note, index) => (
                <Words key={index}>{note}</Words>
              ))}
            </View>
          ) : null}

          {report.rows.map((band, index) => (
            <BandView key={index} band={band} report={report} />
          ))}

          <Words
            fixed
            style={[styles.footer, { textAlign: rtl ? "left" : "right" }]}
            render={({ pageNumber, totalPages }) =>
              report.page_label.replace("{page}", String(pageNumber)).replace("{pages}", String(totalPages))
            }
          />
        </Page>
      </Direction.Provider>
    </Document>
  );
}

/**
 * One band of the dashboard: its widgets side by side, moved to the next page rather than cut. A widget too tall to be
 * sure to fit on a page gets a band of its own after the others, as wide as the page, and continues on the next pages.
 */
function BandView({ band, report }: { band: Band; report: Report }) {
  const long = (widget: Widget) => lines(widget) > LINES_BESIDE_OTHERS;
  const beside = band.widgets.filter((widget) => !long(widget));
  const heading = band.heading ? (
    <Words minPresenceAhead={ROOM_AFTER_A_HEADING} style={styles.heading}>
      {band.heading}
    </Words>
  ) : null;
  return (
    <>
      {beside.length > 0 ? (
        <View wrap={false}>
          {heading}
          <Side widgets={beside} report={report} />
        </View>
      ) : (
        heading
      )}
      {band.widgets.filter(long).map((widget, index) => (
        <View key={index} style={styles.band}>
          <WidgetView widget={widget} report={report} width={contentWidth(report)} last />
        </View>
      ))}
    </>
  );
}

function Side({ widgets, report }: { widgets: Widget[]; report: Report }) {
  const rtl = report.direction === "rtl";
  const total = Math.max(
    12,
    widgets.reduce((sum, widget) => sum + widget.width, 0)
  );
  const room = contentWidth(report) - GAP * Math.max(0, widgets.length - 1);
  return (
    <View style={[styles.band, { flexDirection: rtl ? "row-reverse" : "row" }]}>
      {widgets.map((widget, index) => (
        <WidgetView
          key={index}
          widget={widget}
          report={report}
          width={(room * widget.width) / total}
          last={index === widgets.length - 1}
        />
      ))}
    </View>
  );
}

function WidgetView({ widget, report, width, last }: { widget: Widget; report: Report; width: number; last: boolean }) {
  const rtl = report.direction === "rtl";
  if (widget.plain)
    return (
      <View style={{ width }}>
        {widget.title ? (
          <Words minPresenceAhead={ROOM_AFTER_A_HEADING} style={styles.plainTitle}>
            {widget.title}
          </Words>
        ) : null}
        <View style={{ marginTop: widget.title ? 4 : 0 }}>
          <BodyView body={widget.body} report={report} width={width} />
        </View>
      </View>
    );
  return (
    <View style={[styles.widget, { width, [rtl ? "marginLeft" : "marginRight"]: last ? 0 : GAP }]}>
      <Words style={styles.widgetTitle}>{widget.title}</Words>
      {widget.note ? <Words style={styles.widgetNote}>{widget.note}</Words> : null}
      <View style={styles.widgetBody}>
        <BodyView body={widget.body} report={report} width={width - 2 * WIDGET_PADDING - 2} />
      </View>
    </View>
  );
}

/** About how many lines a widget's body takes, to tell the ones that may not fit on a page. */
function lines(widget: Widget): number {
  const body = widget.body;
  switch (body.kind) {
    case "table":
      return body.rows.length;
    case "text":
      return body.paragraphs.reduce(
        (sum, paragraph) => sum + 1 + Math.ceil(paragraph.length / CHARACTERS_ON_A_LINE),
        0
      );
    case "bar":
      return body.groups.length * (1 + body.series.length);
    case "line":
      return 8 + body.groups.length;
    case "pie":
      return body.slices.length;
    case "timeline":
      return 2 + body.bars.length * 2;
    case "callout":
      return body.paragraphs.reduce((sum, paragraph) => sum + Math.ceil(paragraph.length / CHARACTERS_ON_A_LINE), 2);
    default:
      return 1;
  }
}

/** The width between the margins, in points. */
function contentWidth(report: Report): number {
  const [short, long] = PAGE_SIZES[report.page.size];
  return (report.page.orientation === "landscape" ? long : short) - 2 * MARGIN;
}
