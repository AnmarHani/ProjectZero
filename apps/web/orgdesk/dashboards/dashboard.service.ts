// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "@/orgdesk/services/me.service";
import { OdApiService } from "@/orgdesk/services/od-api.service";
import type { TCardResult, TDashboard, TDashboardRow, TFilterTree } from "./types";

export type TStarter = "work_items" | "requests";
type TNames = Omit<TName, "label">;

class DashboardService extends OdApiService {
  list = () => this.call<{ results: TDashboardRow[] }>("get", "/dashboards/").then(({ results }) => results);
  one = (id: string) => this.call<TDashboard>("get", `/dashboards/${id}/`);
  create = (name: TNames, starter: TStarter | null) => this.call<TDashboard>("post", "/dashboards/", { name, starter });
  rename = (id: string, name: TNames) => this.call<TDashboard>("patch", `/dashboards/${id}/`, { name });
  remove = (id: string) => this.call<void>("delete", `/dashboards/${id}/`);
  /** The numbers of one card, with what the viewer filtered on this visit. */
  cardData = (id: string, cardId: string, filters: TFilterTree) =>
    this.call<TCardResult>("post", `/dashboards/${id}/cards/${cardId}/data/`, { filters });
}

export const dashboardService = new DashboardService();
