// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService, readRefusal } from "@/projectzero/services/pz-api.service";
import { NO_QUICK, quickParams } from "../quick";
import type { TQuick } from "../quick";
import type { TPdfPage } from "./page";

class DashboardPdfService extends PzApiService {
  /** The dashboard as a PDF with the caller's own numbers. `filters` are the ones the screen shows, if any. */
  download = async (
    dashboardId: string,
    page: TPdfPage,
    filters?: object,
    months?: Record<string, string>,
    quick: TQuick = NO_QUICK
  ): Promise<Blob> => {
    try {
      const response = await this.request({
        method: "get",
        url: `/api/pz/dashboards/${dashboardId}/pdf/`,
        params: {
          ...page,
          ...quickParams(quick),
          ...(months && Object.keys(months).length > 0 && { months: JSON.stringify(months) }),
          ...(filters && { filters: JSON.stringify(filters) }),
        },
        responseType: "blob",
      });
      return response.data as Blob;
    } catch (error) {
      throw await readRefusal(error);
    }
  };
}

export const dashboardPdfService = new DashboardPdfService();
