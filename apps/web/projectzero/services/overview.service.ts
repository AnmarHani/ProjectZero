// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "./pz-api.service";
import type { TPersonRef } from "./people.service";

/** Counts only: nobody learns from them what an item is about. */
export type TProjectCounts = {
  id: string;
  name: string;
  managers: TPersonRef[];
  task_count: number;
  member_count: number;
};

export type TRequestNumbers = {
  waiting: number;
  open: number;
  in_progress: number;
  resolved: number;
  /** Not done after 7 days. */
  older: number;
};

export type TRequestCounts = TRequestNumbers & { type: { id: string; label: string }; department: string };

/** Of a department whose requests the reader may open. */
export type TDepartmentRequestCounts = TRequestNumbers & {
  id: string;
  code: string;
  label: string;
  late: number;
  longest: { number: string; since: string } | null;
};

class OverviewService extends PzApiService {
  counts = () => this.call<{ projects: TProjectCounts[]; requests: TRequestCounts[] }>("get", "/overview/");
  requestsIRead = () =>
    this.call<{ results: TDepartmentRequestCounts[] }>("get", "/me/requests-overview/").then(({ results }) => results);
}

export const overviewService = new OverviewService();
