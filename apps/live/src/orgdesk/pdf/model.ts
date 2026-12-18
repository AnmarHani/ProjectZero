// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The report model of design 11.17: everything a PDF shows, already translated. The renderer adds no words of its own.
 */

export const LIMITS = {
  bytes: 2 * 1024 * 1024,
  widgets: 40,
  tableRows: 200,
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

export type NumberBody = { kind: "number"; value: string; caption: string | null };
export type ProgressBody = { kind: "progress"; ratio: number; value: string };
export type ChartGroup = { label: string; values: number[]; texts: string[] };
export type ChartBody = { kind: "bar" | "line"; series: { label: string }[]; groups: ChartGroup[] };
export type PieSlice = { label: string; value: number; text: string };
export type PieBody = { kind: "pie"; slices: PieSlice[] };
export type TableColumn = { label: string; align: "start" | "end" };
export type TableBody = { kind: "table"; columns: TableColumn[]; rows: string[][]; more: string | null };
export type TextBody = { kind: "text"; paragraphs: string[] };
export type MessageBody = { kind: "message"; text: string };
export type Body = NumberBody | ProgressBody | ChartBody | PieBody | TableBody | TextBody | MessageBody;

export type Widget = { width: number; title: string; note: string | null; body: Body };
export type Band = { widgets: Widget[] };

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

const KINDS = ["number", "progress", "bar", "line", "pie", "table", "text", "message"] as const;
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
      return { kind, value: text(raw.value, `${at}.value`), caption: optionalText(raw.caption, `${at}.caption`) };
    case "progress": {
      const ratio = number(raw.ratio, `${at}.ratio`);
      if (ratio < 0 || ratio > 1) wrong(`${at}.ratio`, "not between 0 and 1");
      return { kind, ratio, value: text(raw.value, `${at}.value`) };
    }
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
        return { label: text(group.label, `${here}.label`), values, texts };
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
          return { label: text(slice.label, `${here}.label`), value: size, text: text(slice.text, `${here}.text`) };
        }),
      };
    case "table": {
      const columns = list(raw.columns, `${at}.columns`, LIMITS.columns, (item, here) => {
        const column = object(item, here);
        return {
          label: text(column.label, `${here}.label`),
          align: oneOf(column.align, `${here}.align`, ["start", "end"]),
        };
      });
      if (columns.length === 0) wrong(`${at}.columns`, "empty");
      const rows = list(raw.rows, `${at}.rows`, LIMITS.tableRows, (item, here) => {
        const row = list(item, here, LIMITS.columns, text);
        if (row.length !== columns.length) wrong(here, "needs one cell for each column");
        return row;
      });
      return { kind, columns, rows, more: optionalText(raw.more, `${at}.more`) };
    }
    case "text":
      return { kind, paragraphs: list(raw.paragraphs, `${at}.paragraphs`, LIMITS.list, text) };
    case "message":
      return { kind, text: text(raw.text, `${at}.text`) };
  }
}

function widget(value: unknown, at: string): Widget {
  const raw = object(value, at);
  const width = number(raw.width, `${at}.width`);
  if (!Number.isInteger(width) || width < 1 || width > 12) wrong(`${at}.width`, "not a whole number from 1 to 12");
  return {
    width,
    title: text(raw.title, `${at}.title`),
    note: optionalText(raw.note, `${at}.note`),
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
  const logo = brand.logo === null || brand.logo === undefined ? null : text(brand.logo, "brand.logo");
  if (logo !== null && !LOGO.test(logo)) wrong("brand.logo", "not a PNG or JPEG data address");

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
  if (widgets > LIMITS.widgets) throw new ModelProblem("too_large", `more than ${LIMITS.widgets} widgets`);
  if (tableRows > LIMITS.tableRows) throw new ModelProblem("too_large", `more than ${LIMITS.tableRows} table rows`);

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
    meta: list(raw.meta, "meta", LIMITS.list, (item, at) => {
      const line = object(item, at);
      return { label: text(line.label, `${at}.label`), value: text(line.value, `${at}.value`) };
    }),
    notes: list(raw.notes, "notes", LIMITS.list, text),
    page_label: text(raw.page_label, "page_label"),
    rows: list(bands, "rows", LIMITS.widgets, (item, at) => ({
      widgets: list(object(item, at).widgets, `${at}.widgets`, LIMITS.widgets, widget),
    })),
  };
}
