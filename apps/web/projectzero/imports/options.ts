// SPDX-License-Identifier: AGPL-3.0-only

import type { TDateOrder, TImport, TImportOptions, TImportReview, TUnknownName } from "./service";

export const NEW = "new";
/** The biggest file that the server reads. */
export const MOST_BYTES = 10 * 1024 * 1024;

export const isWorking = (state: TImport["state"]) => ["queued", "running", "undoing"].includes(state);

/** What the person starts from: the columns as the server matched them. */
export const optionsOf = ({ columns, sheet }: TImportReview): TImportOptions => ({
  sheet: sheet.sheet,
  encoding: sheet.encoding,
  separator: sheet.separator,
  columns: Object.fromEntries(columns.flatMap(({ index, field }) => (field ? [[String(index), field]] : []))),
  dates: {},
  values: {},
});

/** The file read in another way has other columns, so what was said about the old ones no longer counts. */
export const readAgain = (
  options: TImportOptions,
  change: Partial<Pick<TImportOptions, "sheet" | "encoding" | "separator">>
): TImportOptions => ({ ...options, ...change, columns: null, dates: {}, values: {} });

const without = <T>(record: Record<string, T>, keys: string[]) =>
  Object.fromEntries(Object.entries(record).filter(([key]) => !keys.includes(key)));

/** Gives a column another field, or none. A field takes one column, so it leaves the one that had it. */
export function withField(options: TImportOptions, column: number, field: string | null): TImportOptions {
  const columns = options.columns ?? {};
  const changed = [
    String(column),
    ...Object.keys(columns).filter((other) => field !== null && columns[other] === field),
  ];
  return {
    ...options,
    columns: { ...without(columns, changed), ...(field === null ? {} : { [column]: field }) },
    dates: without(options.dates, changed),
    values: without(options.values, changed),
  };
}

export const withDates = (options: TImportOptions, column: number, order: TDateOrder): TImportOptions => ({
  ...options,
  dates: { ...options.dates, [column]: order },
});

/** Says what names in the file mean, all of them for one column. */
export const withNames = (options: TImportOptions, column: number, names: Record<string, string>): TImportOptions => ({
  ...options,
  values: { ...options.values, [column]: { ...options.values[column], ...names } },
});

export const answerTo = (options: TImportOptions, { column, value }: TUnknownName): string | undefined =>
  options.values[column]?.[value];

/** The names that the project does not have, by the column they stand in. */
export function byColumn(names: TUnknownName[]): { column: number; names: TUnknownName[] }[] {
  const columns = [...new Set(names.map(({ column }) => column))];
  return columns.map((column) => ({ column, names: names.filter((name) => name.column === column) }));
}
