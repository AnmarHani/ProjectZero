// SPDX-License-Identifier: AGPL-3.0-only

import { isAxiosError } from "axios";
import { OdApiService, toOdError } from "@/orgdesk/services/od-api.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { fileNameOf } from "./query";
import type { TExportFormat } from "./query";

/** What a list or view shows. `cycle` and `module` need their `project`; a workspace view has none. */
export type TWorkItemsExport = {
  project: string | null;
  cycle: string | null;
  module: string | null;
  view: string | null;
  params: Record<string, string | boolean>;
  columns: string[];
  format: TExportFormat;
};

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

class ExportsService extends OdApiService {
  /** The rows as the list finds them, in a file. `name` is the file's name, if the browser may read it. */
  workItems = async (body: TWorkItemsExport): Promise<{ file: Blob; name: string | undefined }> => {
    try {
      const response = await this.request({
        method: "post",
        url: "/api/od/exports/work-items/",
        data: body,
        responseType: "blob",
      });
      const disposition: unknown = response.headers["content-disposition"];
      return {
        file: response.data as Blob,
        name: fileNameOf(typeof disposition === "string" ? disposition : undefined),
      };
    } catch (error) {
      throw await readRefusal(error);
    }
  };
}

export const exportsService = new ExportsService();
