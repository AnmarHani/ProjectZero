// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { TForm, TItemType } from "../types";

/** What a column of a file can become. A table, a ranking and a file need more than one column. */
export const COLUMN_KINDS = [
  "short_text",
  "long_text",
  "choice",
  "choices",
  "dropdown",
  "yes_no",
  "number",
  "scale",
  "stars",
  "date",
  "time",
  "email",
  "phone",
  "link",
] as const;
export type TColumnKind = (typeof COLUMN_KINDS)[number] | "sent_at" | "skip";
export type TOrder = "dmy" | "mdy";
export type TColumn = {
  at: number;
  name: string;
  type: TColumnKind;
  options: string[];
  /** Set when the dates do not say which part of them is the day. */
  order: TOrder | null;
  examples: string[];
  filled: number;
  /** Answers that are none to such a question. */
  left_out: number;
};
type TQuestion = { title: string; type: TItemType };
export type TSheetLook = {
  title: string;
  /** Every row is an answer, or every row is a question. */
  layout: "answers" | "questions";
  sheet: string | null;
  sheets: string[];
  rows: number;
  columns?: TColumn[];
  questions?: TQuestion[];
};
export type TGoogle = {
  state: "off" | "not_set_up" | "signed_out" | "ready";
  account: string | null;
  can_set_up: boolean;
};
export type TLost = "pictures" | "jumps" | "uploads" | "options";
export type TGoogleLook = { title: string; questions: TQuestion[]; lost: TLost[] };
export type TChosen = Pick<TColumn, "at" | "type" | "order">[];

const body = (file: File, sheet: string | null, columns: TChosen, more: Record<string, string> = {}) => {
  const data = new FormData();
  data.append("file", file);
  if (sheet) data.append("sheet", sheet);
  data.append("columns", JSON.stringify(columns.map(({ at, type, order }) => ({ at, type, order }))));
  for (const [key, value] of Object.entries(more)) data.append(key, value);
  return data;
};

class ImportService extends PzApiService {
  look = (file: File, sheet: string | null = null, columns: TChosen = []) =>
    this.call<TSheetLook>("post", "/forms/import/look/", body(file, sheet, columns));
  take = (file: File, sheet: string | null, columns: TChosen, title: string, withAnswers: boolean) =>
    this.call<TForm>("post", "/forms/import/", body(file, sheet, columns, { title, answers: String(withAnswers) }));

  google = () => this.call<TGoogle>("get", "/forms/google/");
  signIn = () => this.call<{ url: string }>("post", "/forms/google/");
  forget = () => this.call<void>("delete", "/forms/google/");
  lookAtGoogle = (address: string) => this.call<TGoogleLook>("post", "/forms/google/look/", { address });
  takeFromGoogle = (address: string, answers: boolean, keepsOn: boolean) =>
    this.call<TForm>("post", "/forms/google/import/", { address, answers, keeps_on: keepsOn });
  lookNow = (id: string) => this.call<TForm>("post", `/forms/${id}/google/`);
  stop = (id: string) => this.call<TForm>("delete", `/forms/${id}/google/`);
}
export const importService = new ImportService();
