// SPDX-License-Identifier: AGPL-3.0-only

import { isHttpError } from "@plane/services";
import type { TEntry } from "@/projectzero/services/access.service";
import type { TName } from "@/projectzero/services/me.service";
import { PzApiService, readRefusal, toPzError } from "@/projectzero/services/pz-api.service";
import type { TDraft, TDraftRequest } from "./ai-draft";
import { NO_QUICK, quickParams } from "./quick";
import type { TQuick } from "./quick";
import type {
  TCard,
  TCardItemsPage,
  TCardItemsQuery,
  TCardKind,
  TCardLayout,
  TCardResult,
  TCardSpec,
  TDashboard,
  TDashboardRow,
  TFilterTree,
  TLayoutPlace,
} from "./types";

type TNames = Omit<TName, "label">;
type TShareEntry = Pick<TEntry, "kind" | "id">;

class DashboardService extends PzApiService {
  draftStatus = () => this.call<{ enabled: boolean }>("get", "/dashboards/ai-draft/");
  draft = (body: TDraftRequest, signal: AbortSignal) =>
    this.call<TDraft>("post", "/dashboards/ai-draft/", body, { signal });
  list = (params: { tab: string }) =>
    this.call<{ results: TDashboardRow[]; can_create?: boolean }>("get", "/dashboards/", undefined, { params });
  one = (id: string) => this.call<TDashboard>("get", `/dashboards/${id}/`);
  /** One without widgets. */
  create = (name: TNames) => this.call<TDashboard>("post", "/dashboards/", { name, starter: null });
  copy = (id: string, name?: TNames) => this.call<TDashboard>("post", `/dashboards/${id}/copy/`, { name });
  pin = (id: string, isPinned: boolean) => this.call<void>(isPinned ? "put" : "delete", `/dashboards/${id}/pin/`);
  rename = (id: string, name: TNames, description?: string) =>
    this.call<TDashboard>("patch", `/dashboards/${id}/`, { name, description });
  saveLayout = (id: string, layout: TLayoutPlace[], version: number) =>
    this.call<TDashboard>("patch", `/dashboards/${id}/`, { layout, version });
  saveFilters = (id: string, filters: TFilterTree) => this.call<TDashboard>("patch", `/dashboards/${id}/`, { filters });
  share = (id: string, sharing: { view: TShareEntry[]; edit: TShareEntry[] }) =>
    this.call<TDashboard>("patch", `/dashboards/${id}/`, { sharing });
  remove = (id: string) => this.call<void>("delete", `/dashboards/${id}/`);
  addCard = (id: string, body: { kind: TCard["kind"]; title: string; spec: TCardSpec; layout: TCardLayout }) =>
    this.call<TCard>("post", `/dashboards/${id}/cards/`, body);
  updateCard = (
    id: string,
    cardId: string,
    body: Partial<{ kind: TCard["kind"]; title: string; spec: TCardSpec; layout: TCardLayout }>
  ) => this.call<TCard>("patch", `/dashboards/${id}/cards/${cardId}/`, body);
  deleteCard = (id: string, cardId: string) => this.call<void>("delete", `/dashboards/${id}/cards/${cardId}/`);
  /** Computes an unsaved widget spec without storing anything. */
  preview = (
    body: { kind: TCardKind; spec: TCardSpec; filters?: TFilterTree },
    signal?: AbortSignal,
    quick: TQuick = NO_QUICK
  ) => this.call<TCardResult>("post", "/dashboards/preview/", body, { signal, params: quickParams(quick) });
  /** The numbers of one card, with what the viewer filtered on this visit. */
  cardData = (
    id: string,
    cardId: string,
    filters: TFilterTree,
    { month, refresh, quick = NO_QUICK }: { month?: string; refresh?: boolean; quick?: TQuick }
  ) =>
    this.call<TCardResult>(
      "post",
      `/dashboards/${id}/cards/${cardId}/data/`,
      refresh ? { filters, refresh } : { filters },
      { params: { month, ...quickParams(quick) } }
    );
  /** The items behind a figure, bar, point, slice or table cell, a page at a time. */
  cardItems = async (
    id: string,
    cardId: string,
    params: TCardItemsQuery,
    quick: TQuick = NO_QUICK
  ): Promise<TCardItemsPage> => {
    const query = new URLSearchParams(quickParams(quick));
    if (params.cursor) query.set("cursor", params.cursor);
    if (params.per_page) query.set("per_page", String(params.per_page));
    const suffix = query.toString() ? `?${query.toString()}` : "";
    try {
      const hasGroup = params.group !== undefined || !!params.empty;
      const response = await this.request({
        method: "post",
        url: `/api/pz/dashboards/${id}/cards/${cardId}/items/${suffix}`,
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
      if (isHttpError(error) && error.response?.status === 404) {
        const parsed = toPzError(error);
        throw parsed.code === "unknown" ? { ...parsed, code: "not_found" } : parsed;
      }
      throw toPzError(error);
    }
  };
  /** The card's groups and values as a CSV file, with the viewer's visit filters. */
  cardCsv = async (
    id: string,
    cardId: string,
    filters?: TFilterTree,
    month?: string,
    quick: TQuick = NO_QUICK
  ): Promise<{ blob: Blob; disposition?: string }> => {
    try {
      const hasFilters = !!filters && Object.keys(filters).length > 0;
      const response = await this.request({
        method: "get",
        url: `/api/pz/dashboards/${id}/cards/${cardId}/data.csv`,
        params: { filters: hasFilters ? JSON.stringify(filters) : undefined, month, ...quickParams(quick) },
        responseType: "blob",
      });
      const disposition =
        typeof response.headers?.["content-disposition"] === "string"
          ? response.headers["content-disposition"]
          : undefined;
      return { blob: response.data as Blob, disposition };
    } catch (error) {
      throw await readRefusal(error);
    }
  };
}

export const dashboardService = new DashboardService();
