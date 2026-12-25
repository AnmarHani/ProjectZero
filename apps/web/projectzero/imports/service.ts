// SPDX-License-Identifier: AGPL-3.0-only

import { API_BASE_URL } from "@plane/constants";
import { PzApiService } from "@/projectzero/services/pz-api.service";

export type TDateOrder = "dmy" | "mdy";

export type TImportProblem = {
  row: number | null;
  /** Its name in the file, "" when the whole row has the problem. */
  column: string;
  message: string;
  value: string;
  is_warning: boolean;
};

export type TImport = {
  id: string;
  state: "draft" | "queued" | "running" | "done" | "undoing" | "undone";
  file_name: string;
  counts: { total?: number; done?: number; failed?: number; left_out?: number; undone?: number; kept?: number };
  created_at: string;
  finished_at: string | null;
  /** Until when it can be taken back, if it can. */
  undo_until: string | null;
  /** The first hundred of `problem_count`. */
  problems: TImportProblem[];
  problem_count: number;
  /** What was changed since, so it stayed when the import was taken back. */
  kept: { id: string; ref: string; name: string }[];
};

export type TImportColumn = {
  index: number;
  name: string;
  samples: string[];
  field: string | null;
  date_order: TDateOrder | "ask" | null;
  /** Its dates can be read in two ways, so the person says which. */
  asks_order: boolean;
};

/** A name in the file that the project does not have. */
export type TUnknownName = {
  column: number;
  field: string;
  value: string;
  rows: number;
  can_make: boolean;
  /** Of a status that would be made for it. */
  group: string | null;
};

/** What the file would become with the options that were sent. */
export type TImportReview = TImport & {
  sheet: {
    kind: "csv" | "xlsx";
    sheets: string[];
    sheet: string | null;
    encoding: string | null;
    separator: string | null;
  };
  columns: TImportColumn[];
  fields: { key: string; label: string; is_custom: boolean }[];
  unknown: TUnknownName[];
  choices: Record<string, { id: string; label: string }[]>;
  preview: {
    /** The columns of the file that are shown, in the order of `cells`. */
    columns: number[];
    rows: { row: number; cells: string[]; wrong: boolean; wrong_columns: (number | null)[] }[];
  };
  row_counts: { all: number; ready: number };
  has_title: boolean;
};

/** Everything is by the place of the column in the file. */
export type TImportOptions = {
  sheet: string | null;
  encoding: string | null;
  separator: string | null;
  /** null lets the server match the columns by their names. */
  columns: Record<string, string> | null;
  dates: Record<string, TDateOrder>;
  /** For each name that the project does not have: the ID of what it means, "new" or "". */
  values: Record<string, Record<string, string>>;
};

class ImportService extends PzApiService {
  private of = (projectId: string, id?: string) => `/projects/${projectId}/imports/${id ? `${id}/` : ""}`;

  /** The person's own, as long as they can be taken back. */
  recent = (projectId: string) => this.call<{ results: TImport[] }>("get", this.of(projectId));
  read = (projectId: string, id: string) => this.call<TImport>("get", this.of(projectId, id));
  begin = (projectId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return this.call<TImportReview>("post", this.of(projectId), form);
  };
  review = (projectId: string, id: string, options: TImportOptions) =>
    this.call<TImportReview>("post", `${this.of(projectId, id)}review/`, options);
  start = (projectId: string, id: string, body: TImportOptions & { leave_out: boolean; automations: boolean }) =>
    this.call<TImport>("post", `${this.of(projectId, id)}start/`, body);
  undo = (projectId: string, id: string) => this.call<TImport>("post", `${this.of(projectId, id)}undo/`);
  /** Every problem as a CSV file. */
  problems = (projectId: string, id: string) => `${API_BASE_URL}/api/pz${this.of(projectId, id)}problems/`;
}

export const importService = new ImportService();
