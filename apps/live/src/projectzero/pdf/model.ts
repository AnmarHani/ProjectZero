// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The report model: everything a PDF shows, already translated. The renderer adds no words of its own.
 */

export const LIMITS = {
  bytes: 2 * 1024 * 1024,
  widgets: 40,
  tableRows: 200,
  /** What a report with a cover may hold instead. It is made in the background, so it may take longer. */
  document: { widgets: 120, tableRows: 700 },
  text: 5_000,
  list: 200,
  series: 8,
  groups: 60,
  slices: 12,
  columns: 12,
};

export type Locale = "en" | "ar";
export type Direction = "ltr" | "rtl";
export type PageSize = "A4" | "LETTER";
export type Orientation = "landscape" | "portrait";

/** `change` says in words how the number moved. A `color` is the one that this status or priority has everywhere. */
export type NumberBody = { kind: "number"; value: string; caption: string | null; change: string | null };
export type ProgressBody = { kind: "progress"; ratio: number; value: string };
export type ChartGroup = { label: string; values: number[]; texts: string[]; color: string | null };
export type ChartBody = { kind: "bar" | "line"; series: { label: string }[]; groups: ChartGroup[] };
export type PieSlice = { label: string; value: number; text: string; color: string | null };
export type PieBody = { kind: "pie"; slices: PieSlice[] };
/** `width` is the share of a column beside the others. */
export type TableColumn = { label: string; align: "start" | "end"; width: number };
export type TableBody = { kind: "table"; columns: TableColumn[]; rows: string[][]; more: string | null };
export type TextBody = { kind: "text"; paragraphs: string[] };
/** Places on it are shares of its length, 0 at the first day and 1 after the last one. */
export type TimelineBar = {
  label: string;
  text: string;
  start: number;
  end: number;
  done: number;
  /** One day that everything leads to, drawn as a diamond at its end. */
  milestone: boolean;
};
export type TimelineBody = {
  kind: "timeline";
  from: string;
  to: string;
  /** The months, instead of the first and the last day. */
  ticks: { at: number; label: string }[];
  today: { at: number; label: string } | null;
  bars: TimelineBar[];
};
/** A few short facts side by side. */
export type FactsBody = { kind: "facts"; facts: { label: string; value: string }[] };
/** How it stands: a short word in its colour, and what is said about it. */
export type CalloutBody = { kind: "callout"; color: string | null; label: string; paragraphs: string[] };
export type MessageBody = { kind: "message"; text: string };
export type Body =
  | NumberBody
  | ProgressBody
  | ChartBody
  | PieBody
  | TableBody
  | TimelineBody
  | TextBody
  | MessageBody
  | FactsBody
  | CalloutBody;

/** A `plain` one stands on the page itself, without a frame. */
export type Widget = { width: number; title: string; note: string | null; plain: boolean; body: Body };
/** A `heading` begins a section. */
export type Band = { heading: string | null; widgets: Widget[] };

/** The first page of a report that is handed to somebody. */
export type Cover = {
  kind: string;
  for: string | null;
  client_logo: string | null;
  lines: { label: string; value: string }[];
  /** The project from its first day to its last: where it is today, and its milestones. */
  path: { from: string; to: string; today: number | null; stops: { at: number; done: boolean }[] } | null;
};

export type Report = {
  version: 1;
  locale: Locale;
  direction: Direction;
  page: { size: PageSize; orientation: Orientation };
  brand: { name: string; color: string; logo: string | null };
  title: string;
  subtitle: string | null;
  meta: { label: string; value: string }[];
  notes: string[];
  page_label: string;
  cover: Cover | null;
  /** At the top of each page after the cover. */
  running: string | null;
  rows: Band[];
};

/** Why a model is refused: `too_large` answers 413, `invalid_model` 422. `problem` names the first wrong place. */
export class ModelProblem extends Error {
  constructor(
    readonly code: "too_large" | "invalid_model",
    readonly problem: string
  ) {
    super(problem);
  }
}

const KINDS = [
  "number",
  "progress",
  "bar",
  "line",
  "pie",
  "table",
  "timeline",
  "text",
  "message",
  "facts",
  "callout",
] as const;
const COLOR = /^#[0-9a-fA-F]{6}$/;
const LOGO = /^data:image\/(png|jpeg);base64,[A-Za-z0-9+/]+={0,2}$/;

type Raw = Record<string, unknown>;

const wrong = (at: string, why: string): never => {
  throw new ModelProblem("invalid_model", `${at}: ${why}`);
};

const object = (value: unknown, at: string): Raw =>
  value !== null && typeof value === "object" && !Array.isArray(value) ? (value as Raw) : wrong(at, "not an object");

const text = (value: unknown, at: string): string =>
  typeof value === "string" && value.length <= LIMITS.text ? value : wrong(at, "not a text");

const optionalText = (value: unknown, at: string): string | null =>
  value === null || value === undefined ? null : text(value, at);

const number = (value: unknown, at: string): number =>
  typeof value === "number" && Number.isFinite(value) ? value : wrong(at, "not a number");

const share = (value: unknown, at: string): number => {
  const found = number(value, at);
  return found < 0 || found > 1 ? wrong(at, "not between 0 and 1") : found;
};

const optionalColor = (value: unknown, at: string): string | null => {
  const found = optionalText(value, at);
  return found === null || COLOR.test(found) ? found : wrong(at, "not a colour like #1F6FEB");
};

const oneOf = <T extends string>(value: unknown, at: string, choices: readonly T[]): T =>
  choices.includes(value as T) ? (value as T) : wrong(at, `not one of ${choices.join(", ")}`);

const list = <T>(value: unknown, at: string, most: number, read: (item: unknown, at: string) => T): T[] => {
  if (!Array.isArray(value)) return wrong(at, "not a list");
  if (value.length > most) return wrong(at, `more than ${most}`);
  return value.map((item, index) => read(item, `${at}[${index}]`));
};

function body(value: unknown, at: string): Body {
  const raw = object(value, at);
  const kind = oneOf(raw.kind, `${at}.kind`, KINDS);
  switch (kind) {
    case "number":
      return {
        kind,
        value: text(raw.value, `${at}.value`),
        caption: optionalText(raw.caption, `${at}.caption`),
        change: optionalText(raw.change, `${at}.change`),
      };
    case "progress":
      return { kind, ratio: share(raw.ratio, `${at}.ratio`), value: text(raw.value, `${at}.value`) };
    case "bar":
    case "line": {
      const series = list(raw.series, `${at}.series`, LIMITS.series, (item, here) => ({
        label: text(object(item, here).label, `${here}.label`),
      }));
      if (series.length === 0) wrong(`${at}.series`, "empty");
      const groups = list(raw.groups, `${at}.groups`, LIMITS.groups, (item, here) => {
        const group = object(item, here);
        const values = list(group.values, `${here}.values`, LIMITS.series, number);
        const texts = list(group.texts, `${here}.texts`, LIMITS.series, text);
        if (values.length !== series.length || texts.length !== series.length) {
          wrong(here, "needs one value and one text for each series");
        }
        return {
          label: text(group.label, `${here}.label`),
          values,
          texts,
          color: optionalColor(group.color, `${here}.color`),
        };
      });
      return { kind, series, groups };
    }
    case "pie":
      return {
        kind,
        slices: list(raw.slices, `${at}.slices`, LIMITS.slices, (item, here) => {
          const slice = object(item, here);
          const size = number(slice.value, `${here}.value`);
          if (size < 0) wrong(`${here}.value`, "below 0");
          return {
            label: text(slice.label, `${here}.label`),
            value: size,
            text: text(slice.text, `${here}.text`),
            color: optionalColor(slice.color, `${here}.color`),
          };
        }),
      };
    case "table": {
      const columns = list(raw.columns, `${at}.columns`, LIMITS.columns, (item, here) => {
        const column = object(item, here);
        return {
          label: text(column.label, `${here}.label`),
          align: oneOf(column.align, `${here}.align`, ["start", "end"]),
          width: column.width === undefined ? 1 : number(column.width, `${here}.width`),
        };
      });
      if (columns.length === 0) wrong(`${at}.columns`, "empty");
      const rows = list(raw.rows, `${at}.rows`, LIMITS.document.tableRows, (item, here) => {
        const row = list(item, here, LIMITS.columns, text);
        if (row.length !== columns.length) wrong(here, "needs one cell for each column");
        return row;
      });
      return { kind, columns, rows, more: optionalText(raw.more, `${at}.more`) };
    }
    case "timeline": {
      const today = raw.today === null || raw.today === undefined ? null : object(raw.today, `${at}.today`);
      return {
        kind,
        from: text(raw.from, `${at}.from`),
        to: text(raw.to, `${at}.to`),
        ticks: list(raw.ticks ?? [], `${at}.ticks`, LIMITS.groups, (item, here) => {
          const tick = object(item, here);
          return { at: share(tick.at, `${here}.at`), label: text(tick.label, `${here}.label`) };
        }),
        today: today && { at: share(today.at, `${at}.today.at`), label: text(today.label, `${at}.today.label`) },
        bars: list(raw.bars, `${at}.bars`, LIMITS.groups, (item, here) => {
          const bar = object(item, here);
          const [start, end] = [share(bar.start, `${here}.start`), share(bar.end, `${here}.end`)];
          if (end < start) wrong(here, "ends before it starts");
          return {
            label: text(bar.label, `${here}.label`),
            text: text(bar.text, `${here}.text`),
            start,
            end,
            done: share(bar.done, `${here}.done`),
            milestone: bar.milestone === true,
          };
        }),
      };
    }
    case "text":
      return { kind, paragraphs: list(raw.paragraphs, `${at}.paragraphs`, LIMITS.list, text) };
    case "message":
      return { kind, text: text(raw.text, `${at}.text`) };
    case "facts":
      return { kind, facts: list(raw.facts, `${at}.facts`, LIMITS.columns, line) };
    case "callout":
      return {
        kind,
        color: optionalColor(raw.color, `${at}.color`),
        label: text(raw.label, `${at}.label`),
        paragraphs: list(raw.paragraphs, `${at}.paragraphs`, LIMITS.list, text),
      };
  }
}

function line(value: unknown, at: string): { label: string; value: string } {
  const raw = object(value, at);
  return { label: text(raw.label, `${at}.label`), value: text(raw.value, `${at}.value`) };
}

/** A picture is longer than any text may be. The size of the whole report limits it. */
function picture(value: unknown, at: string): string | null {
  if (value === null || value === undefined) return null;
  return typeof value === "string" && LOGO.test(value) ? value : wrong(at, "not a PNG or JPEG data address");
}

function cover(value: unknown): Cover | null {
  if (value === null || value === undefined) return null;
  const raw = object(value, "cover");
  const path = raw.path === null || raw.path === undefined ? null : object(raw.path, "cover.path");
  return {
    kind: text(raw.kind, "cover.kind"),
    for: optionalText(raw.for, "cover.for"),
    client_logo: picture(raw.client_logo, "cover.client_logo"),
    lines: list(raw.lines, "cover.lines", LIMITS.columns, line),
    path: path && {
      from: text(path.from, "cover.path.from"),
      to: text(path.to, "cover.path.to"),
      today: path.today === null || path.today === undefined ? null : share(path.today, "cover.path.today"),
      stops: list(path.stops, "cover.path.stops", LIMITS.columns, (item, at) => {
        const stop = object(item, at);
        return { at: share(stop.at, `${at}.at`), done: stop.done === true };
      }),
    },
  };
}

function widget(value: unknown, at: string): Widget {
  const raw = object(value, at);
  const width = number(raw.width, `${at}.width`);
  if (!Number.isInteger(width) || width < 1 || width > 12) wrong(`${at}.width`, "not a whole number from 1 to 12");
  return {
    width,
    title: text(raw.title, `${at}.title`),
    note: optionalText(raw.note, `${at}.note`),
    plain: raw.plain === true,
    body: body(raw.body, `${at}.body`),
  };
}

/** The model in `value`, checked. Throws a ModelProblem. */
export function readReport(value: unknown): Report {
  const raw = object(value, "report");
  if (raw.version !== 1) wrong("version", "only version 1 is known");
  const page = object(raw.page, "page");
  const brand = object(raw.brand, "brand");
  const color = text(brand.color, "brand.color");
  if (!COLOR.test(color)) wrong("brand.color", "not a colour like #1F6FEB");
  const logo = picture(brand.logo, "brand.logo");
  const first = cover(raw.cover);
  const most = first ? LIMITS.document : LIMITS;

  // The size is checked before each widget, so that a model that is too large says so, and not what is wrong in it.
  const bands = Array.isArray(raw.rows) ? raw.rows : wrong("rows", "not a list");
  let widgets = 0;
  let tableRows = 0;
  for (const band of bands) {
    const inBand = (band as Raw | null)?.widgets;
    for (const item of Array.isArray(inBand) ? inBand : []) {
      widgets += 1;
      const rows = (item as { body?: { kind?: unknown; rows?: unknown } } | null)?.body;
      if (rows?.kind === "table" && Array.isArray(rows.rows)) tableRows += rows.rows.length;
    }
  }
  if (widgets > most.widgets) throw new ModelProblem("too_large", `more than ${most.widgets} widgets`);
  if (tableRows > most.tableRows) throw new ModelProblem("too_large", `more than ${most.tableRows} table rows`);

  return {
    version: 1,
    locale: oneOf(raw.locale, "locale", ["en", "ar"]),
    direction: oneOf(raw.direction, "direction", ["ltr", "rtl"]),
    page: {
      size: oneOf(page.size, "page.size", ["A4", "LETTER"]),
      orientation: oneOf(page.orientation, "page.orientation", ["landscape", "portrait"]),
    },
    brand: { name: text(brand.name, "brand.name"), color, logo },
    title: text(raw.title, "title"),
    subtitle: optionalText(raw.subtitle, "subtitle"),
    meta: list(raw.meta, "meta", LIMITS.list, line),
    notes: list(raw.notes, "notes", LIMITS.list, text),
    page_label: text(raw.page_label, "page_label"),
    cover: first,
    running: optionalText(raw.running, "running"),
    rows: list(bands, "rows", most.widgets, (item, at) => ({
      heading: optionalText(object(item, at).heading, `${at}.heading`),
      widgets: list(object(item, at).widgets, `${at}.widgets`, most.widgets, widget),
    })),
  };
}
