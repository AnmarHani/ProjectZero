/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { normalizeAPIRequestURL } from "./helpers/url";
import type { HttpConfig, HttpResponse } from "./http";
import { http } from "./http";

/** PROJECTZERO-PATCH(H1): Base class of every service that calls the server. A refused call throws an `HttpError`. */
export abstract class APIService {
  protected baseURL: string;

  constructor(
    baseURL: string,
    private readonly defaults: HttpConfig = {}
  ) {
    this.baseURL = baseURL;
  }

  /** What a failed call throws. A subclass can do more here. */
  protected failure(error: unknown): unknown {
    return error;
  }

  async request(config: HttpConfig = {}): Promise<HttpResponse> {
    try {
      return await http({
        baseURL: this.baseURL,
        withCredentials: true,
        ...this.defaults,
        ...config,
        url: config.url && normalizeAPIRequestURL(config.url, this.baseURL),
      });
    } catch (error) {
      throw this.failure(error);
    }
  }

  get(url: string, params: HttpConfig = {}, config: HttpConfig = {}) {
    return this.request({ ...params, ...config, method: "get", url });
  }

  post(url: string, data: unknown = {}, config: HttpConfig = {}) {
    return this.request({ ...config, method: "post", url, data });
  }

  put(url: string, data: unknown = {}, config: HttpConfig = {}) {
    return this.request({ ...config, method: "put", url, data });
  }

  patch(url: string, data: unknown = {}, config: HttpConfig = {}) {
    return this.request({ ...config, method: "patch", url, data });
  }

  delete(url: string, data?: unknown, config: HttpConfig = {}) {
    return this.request({ data, ...config, method: "delete", url });
  }
}
