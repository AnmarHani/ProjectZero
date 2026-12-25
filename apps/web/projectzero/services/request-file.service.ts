// SPDX-License-Identifier: AGPL-3.0-only

import { API_BASE_URL } from "@plane/constants";
import type { TFileValue } from "@/projectzero/fields/types";
import { FileUploadService } from "@/services/file-upload.service";
import { PzApiService } from "./pz-api.service";
import type { TPzError } from "./pz-api.service";

/** What the file is for: the answer to a question, a comment, or without either the request itself. */
export type TFilePurpose = { field_id?: string; comment?: true };

type TUpload = { file: TFileValue; upload: { url: string; fields: Record<string, string> } };

/** Where a file is downloaded. The server asks each time whether the person may open it. */
export const requestFileHref = (requestId: string, fileId: string) =>
  `${API_BASE_URL}/api/pz/requests/${requestId}/files/${fileId}/`;

class RequestFileService extends PzApiService {
  /** Sends it straight to the storage. The server then looks at what arrived. `onProgress` gets 0 to 100. */
  send = async (requestId: string, file: File, purpose: TFilePurpose = {}, onProgress?: (percent: number) => void) => {
    const { name, size } = file;
    const address = `/requests/${requestId}/files/`;
    const begun = await this.call<TUpload>("post", address, { name, size, ...purpose });
    const form = new FormData();
    Object.entries(begun.upload.fields).forEach(([key, value]) => form.append(key, value));
    // The storage reads nothing that comes after the file.
    form.append("file", file);
    await new FileUploadService()
      .uploadFile(begun.upload.url, form, ({ progress = 0 }) => onProgress?.(Math.round(progress * 100)))
      .catch(() => {
        const refusal: TPzError = { code: "network", message: "", details: {} };
        throw refusal;
      });
    return this.call<TFileValue>("post", `${address}${begun.file.id}/`);
  };
  remove = (requestId: string, fileId: string) => this.call<void>("delete", `/requests/${requestId}/files/${fileId}/`);
}

export const requestFileService = new RequestFileService();
