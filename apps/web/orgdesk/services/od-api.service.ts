/** SPDX-License-Identifier: AGPL-3.0-only */

import type { AxiosRequestConfig } from "axios";
import { isAxiosError } from "axios";
import { API_BASE_URL } from "@plane/constants";
import { APIService } from "@/services/api.service";

/** The body of every error our API sends. `message` is already in the reader's language. */
export type TOdError = {
  code: string;
  message: string;
  details: Record<string, unknown>;
};

/** Always gives an error with a `code`, also when the answer did not come from our API or never arrived. */
export const toOdError = (error: unknown): TOdError => {
  const body: unknown = isAxiosError(error) ? error.response?.data : undefined;
  if (body && typeof body === "object" && "code" in body && typeof body.code === "string") {
    const { message, details } = body as Partial<TOdError>;
    return { code: body.code, message: message ?? "", details: details ?? {} };
  }
  return { code: isAxiosError(error) && !error.response ? "network" : "unknown", message: "", details: {} };
};

/**
 * Base class for our services. Addresses are relative to /api/od, and calls throw a `TOdError`. An address of Plane
 * that our server answers is written in full, from "/api/" on.
 */
export class OdApiService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  protected async call<T>(
    method: "get" | "post" | "put" | "patch" | "delete",
    path: string,
    data?: object,
    config: AxiosRequestConfig = {}
  ): Promise<T> {
    try {
      const url = path.startsWith("/api/") ? path : `/api/od${path}`;
      const response = await this.request({ ...config, method, url, data });
      return response.data as T;
    } catch (error) {
      throw toOdError(error);
    }
  }
}
