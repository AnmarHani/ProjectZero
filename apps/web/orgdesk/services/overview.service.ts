// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";
import type { TPersonRef } from "./people.service";

/** Counts only: nobody learns from them what an item is about. */
export type TProjectCounts = {
  id: string;
  name: string;
  managers: TPersonRef[];
  task_count: number;
  member_count: number;
};

class OverviewService extends OdApiService {
  projects = () => this.call<{ projects: TProjectCounts[] }>("get", "/overview/").then(({ projects }) => projects);
}

export const overviewService = new OverviewService();
