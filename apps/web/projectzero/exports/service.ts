// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService, readRefusal } from "@/projectzero/services/pz-api.service";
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

class ExportsService extends PzApiService {
  /** The rows as the list finds them, in a file. `name` is the file's name, if the browser may read it. */
  workItems = async (body: TWorkItemsExport): Promise<{ file: Blob; name: string | undefined }> => {
    try {
      const response = await this.request({
        method: "post",
        url: "/api/pz/exports/work-items/",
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
