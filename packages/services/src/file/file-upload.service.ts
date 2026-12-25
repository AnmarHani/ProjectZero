/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { APIService } from "../api.service";
import type { HttpConfig } from "../http";
import { isHttpError } from "../http";

/** Sends files to a signed address of the storage. */
export class FileUploadService extends APIService {
  private upload?: AbortController;

  constructor() {
    super("");
  }

  async uploadFile(url: string, data: FormData, onUploadProgress?: HttpConfig["onUploadProgress"]): Promise<void> {
    this.upload = new AbortController();
    try {
      const response = await this.post(url, data, {
        signal: this.upload.signal,
        withCredentials: false,
        onUploadProgress,
      });
      return response.data;
    } catch (error) {
      if (!isHttpError(error)) throw error;
      if (error.code !== "ERR_CANCELED") throw error.response?.data;
    }
  }

  cancelUpload() {
    this.upload?.abort();
  }
}
