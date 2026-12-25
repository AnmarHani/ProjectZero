/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { HttpConfig, HttpResponse } from "@plane/services";
import { APIService as BaseService } from "@plane/services";
import { env } from "@/env";
import { AppError } from "@/lib/errors";

export abstract class APIService extends BaseService {
  private header: Record<string, string> = {};

  constructor(baseURL?: string) {
    super(baseURL || env.API_BASE_URL, { timeout: 20000 });
  }

  protected override failure(error: unknown) {
    return new AppError(error);
  }

  override async request(config: HttpConfig = {}): Promise<HttpResponse> {
    const response = await super.request(config);
    // The documents are read with Node's own type.
    if (response.data instanceof ArrayBuffer) response.data = Buffer.from(response.data);
    return response;
  }

  setHeader(key: string, value: string) {
    this.header[key] = value;
  }

  getHeader() {
    return this.header;
  }
}
