// SPDX-License-Identifier: AGPL-3.0-only

import { isAxiosError } from "axios";
import { OdApiService, toOdError } from "@/orgdesk/services/od-api.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TPdfPage } from "./page";

/** A refusal comes as a file too, because a file was asked for. Reads it back as our error. */
const readRefusal = async (error: unknown): Promise<TOdError> => {
  if (isAxiosError(error) && error.response?.data instanceof Blob) {
    try {
      error.response.data = JSON.parse(await error.response.data.text());
    } catch {
      // Not our error body, so `toOdError` calls it "unknown".
      error.response.data = undefined;
    }
  }
  return toOdError(error);
};

class DashboardPdfService extends OdApiService {
  /** The dashboard as a PDF with the caller's own numbers. `filters` are the ones the screen shows, if any. */
  download = async (dashboardId: string, page: TPdfPage, filters?: object): Promise<Blob> => {
    try {
      const response = await this.request({
        method: "get",
        url: `/api/od/dashboards/${dashboardId}/pdf/`,
        params: { ...page, ...(filters && { filters: JSON.stringify(filters) }) },
        responseType: "blob",
      });
      return response.data as Blob;
    } catch (error) {
      throw await readRefusal(error);
    }
  };
}

export const dashboardPdfService = new DashboardPdfService();
