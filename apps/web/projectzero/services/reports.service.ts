// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "./pz-api.service";
import type { THealth } from "./projects-overview.service";

export type TReportKind = "plan" | "progress";
export type TReportSection =
  | "summary"
  | "milestones"
  | "timeline"
  | "tasks"
  | "status"
  | "done"
  | "next"
  | "risks"
  | "cards"
  | "budget";
export type TReportGroup = "module" | "cycle" | "status" | "none";

/** What the window "New report" sends, and what a report was made with. */
export type TReportOptions = {
  kind: TReportKind;
  title: string;
  locale: "en" | "ar";
  size: "A4" | "LETTER";
  orientation: "portrait" | "landscape";
  from: string | null;
  to: string | null;
  client: string | null;
  sections: TReportSection[];
  /** `status`, `priority`, `start`, `due`, or `customproperty_` and the ID of a field. */
  columns: string[];
  group: TReportGroup;
  cards: string[];
  status_text: string;
  risks_text: string;
  people: boolean;
  money: boolean;
  estimates: boolean;
};

export type TReport = {
  id: string;
  project_id: string;
  kind: TReportKind;
  title: string;
  state: "waiting" | "ready" | "failed";
  locale: "en" | "ar";
  client: { id: string; name: string } | null;
  made_by: string | null;
  made_at: string;
  /** Null until it is ready. */
  file_url: string | null;
  can: ("make_again" | "delete")[];
};

/** What the window needs, for whoever may make a report. */
export type TReportStart = {
  /** Where the organization is. */
  today: string;
  last: Partial<Record<TReportKind, TReportOptions>>;
  project: { name: string; starts: string | null; ends: string | null; health: THealth };
  phases: { module: boolean; cycle: boolean; estimates: boolean };
  clients: { id: string; name: string }[];
};
export type TProjectReports = { results: TReport[]; can: ("create" | "see_money")[] } & Partial<TReportStart>;
export type TReportWidget = { id: string; title: string; kind: string };
export type TReportWidgets = { name: string; widgets: TReportWidget[] }[];

class ReportsService extends PzApiService {
  ofProject = (projectId: string) => this.call<TProjectReports>("get", `/projects/${projectId}/reports/`);
  widgets = (projectId: string) =>
    this.call<{ results: TReportWidgets }>("get", `/projects/${projectId}/reports/widgets/`).then(
      ({ results }) => results
    );
  make = (projectId: string, options: TReportOptions) =>
    this.call<TReport>("post", `/projects/${projectId}/reports/`, options);
  preview = (projectId: string, options: TReportOptions, signal: AbortSignal) =>
    this.call<Blob>("post", `/projects/${projectId}/reports/preview/`, options, { responseType: "blob", signal });
  again = (reportId: string) => this.call<TReport>("post", `/reports/${reportId}/again/`);
  remove = (reportId: string) => this.call<void>("delete", `/reports/${reportId}/`);
}

export const reportsService = new ReportsService();
