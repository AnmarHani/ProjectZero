// SPDX-License-Identifier: AGPL-3.0-only

import { isAxiosError } from "axios";
import type { TEntry } from "@/orgdesk/services/access.service";
import type { TName } from "@/orgdesk/services/me.service";
import { OdApiService, toOdError } from "@/orgdesk/services/od-api.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type {
  TCardItemsPage,
  TCardItemsQuery,
  TCardResult,
  TDashboard,
  TDashboardRow,
  TFilterTree,
  TLayoutPlace,
} from "./types";

export type TStarter = "work_items" | "requests";
type TNames = Omit<TName, "label">;
type TShareEntry = Pick<TEntry, "kind" | "id">;

/** A refusal on a file download arrives as a Blob; parse it back into our error shape. */
async function readBlobError(error: unknown): Promise<TOdError> {
  if (isAxiosError(error) && error.response?.data instanceof Blob) {
    try {
      error.response.data = JSON.parse(await error.response.data.text());
    } catch {
      error.response.data = undefined;
    }
  }
  return toOdError(error);
}

class DashboardService extends OdApiService {
  list = () => this.call<{ results: TDashboardRow[] }>("get", "/dashboards/").then(({ results }) => results);
  one = (id: string) => this.call<TDashboard>("get", `/dashboards/${id}/`);
  create = (name: TNames, starter: TStarter | null) => this.call<TDashboard>("post", "/dashboards/", { name, starter });
  rename = (id: string, name: TNames) => this.call<TDashboard>("patch", `/dashboards/${id}/`, { name });
  saveLayout = (id: string, layout: TLayoutPlace[], version: number) =>
    this.call<TDashboard>("patch", `/dashboards/${id}/`, { layout, version });
  share = (id: string, sharing: { view: TShareEntry[]; edit: TShareEntry[] }) =>
    this.call<TDashboard>("patch", `/dashboards/${id}/`, { sharing });
  remove = (id: string) => this.call<void>("delete", `/dashboards/${id}/`);
  /** The numbers of one card, with what the viewer filtered on this visit. */
  cardData = (id: string, cardId: string, filters: TFilterTree) =>
    this.call<TCardResult>("post", `/dashboards/${id}/cards/${cardId}/data/`, { filters });
  /** The items behind a figure, bar, point, slice or table cell, a page at a time. */
  cardItems = async (id: string, cardId: string, params: TCardItemsQuery): Promise<TCardItemsPage> => {
    const query = new URLSearchParams();
    if (params.cursor) query.set("cursor", params.cursor);
    if (params.per_page) query.set("per_page", String(params.per_page));
    const suffix = query.toString() ? `?${query.toString()}` : "";
    try {
      const hasGroup = params.group !== undefined || !!params.empty;
      const response = await this.request({
        method: "post",
        url: `/api/od/dashboards/${id}/cards/${cardId}/items/${suffix}`,
        data: {
          filters: params.filters,
          ...(hasGroup && {
            group: {
              key: params.group ?? null,
              empty: !!params.empty,
            },
          }),
          ...(params.cursor && { cursor: params.cursor }),
          ...(params.per_page && { per_page: params.per_page }),
        },
      });
      return response.data as TCardItemsPage;
    } catch (error) {
      if (isAxiosError(error) && error.response?.status === 404) {
        const parsed = toOdError(error);
        throw parsed.code === "unknown" ? { ...parsed, code: "not_found" } : parsed;
      }
      throw toOdError(error);
    }
  };
  /** The card's groups and values as a CSV file, with the viewer's visit filters. */
  cardCsv = async (
    id: string,
    cardId: string,
    filters?: TFilterTree
  ): Promise<{ blob: Blob; disposition?: string }> => {
    try {
      const hasFilters = !!filters && Object.keys(filters).length > 0;
      const response = await this.request({
        method: "get",
        url: `/api/od/dashboards/${id}/cards/${cardId}/data.csv`,
        params: hasFilters ? { filters: JSON.stringify(filters) } : undefined,
        responseType: "blob",
      });
      const disposition =
        typeof response.headers?.["content-disposition"] === "string"
          ? response.headers["content-disposition"]
          : undefined;
      return { blob: response.data as Blob, disposition };
    } catch (error) {
      throw await readBlobError(error);
    }
  };
}

export const dashboardService = new DashboardService();
