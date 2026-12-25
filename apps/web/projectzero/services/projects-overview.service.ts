// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import { PzApiService } from "./pz-api.service";

export type THealthStatus = "on_track" | "at_risk" | "late";
export type THealthReason = {
  code: "milestone_late" | "end_passed" | "over_budget" | "budget_ahead" | "tasks_late" | "nothing_to_go_by";
  count?: number;
  date?: string;
};

/** What was chosen, or else what the dates and the budget suggest. Null when they say nothing. */
export type THealth = {
  status: THealthStatus | null;
  suggested: THealthStatus | null;
  reasons: THealthReason[];
  chosen: { reason: string; by: string | null; at: string } | null;
};

export type TProjectRow = {
  id: string;
  identifier: string;
  name: string;
  logo_props: TLogoProps;
  manager: { id: string; name: string } | null;
  clients: { id: string; name: string }[];
  /** Tasks that the reader may open. Cancelled ones do not count. */
  done: number;
  total: number;
  late: number;
  starts: string | null;
  ends: string | null;
  health: THealth;
  /** Null without a budget, and for whoever may not see money. */
  money: { amount: string; spent: string; currency: string; share: number | null } | null;
  can: ("set_health" | "see_money")[];
};

export type TOverviewView = { id: string; name: string; query: string };
export type TProjectsOverview = { results: TProjectRow[]; views: TOverviewView[] };
export type TOverviewFormat = "xlsx" | "csv";

class ProjectsOverviewService extends PzApiService {
  load = () => this.call<TProjectsOverview>("get", "/projects/overview/");
  /** Without a status, the suggestion counts again. */
  setHealth = (projectId: string, status: THealthStatus | null, reason: string) =>
    this.call<TProjectRow>("put", `/projects/${projectId}/health/`, { status, reason });
  keepView = (name: string, query: string) =>
    this.call<TOverviewView>("post", "/projects/overview/views/", { name, query });
  forgetView = (viewId: string) => this.call<void>("delete", `/projects/overview/views/${viewId}/`);
  /** The projects of the page in their order, as a file. */
  export = (projects: string[], format: TOverviewFormat) =>
    this.call<Blob>("post", "/projects/overview/export/", { projects, format }, { responseType: "blob" });
}

export const projectsOverviewService = new ProjectsOverviewService();
