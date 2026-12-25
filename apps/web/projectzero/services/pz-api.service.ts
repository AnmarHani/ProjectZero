/** SPDX-License-Identifier: AGPL-3.0-only */

import type { HttpConfig } from "@plane/services";
import { isHttpError } from "@plane/services";
import { API_BASE_URL } from "@plane/constants";
import { APIService } from "@/services/api.service";

/** The body of every error our API sends. `message` is already in the reader's language. */
export type TPzError = {
  code: string;
  message: string;
  details: Record<string, unknown>;
};

/** Always gives an error with a `code`, also when the answer did not come from our API or never arrived. */
export const toPzError = (error: unknown): TPzError => {
  const body: unknown = isHttpError(error) ? error.response?.data : undefined;
  if (body && typeof body === "object" && "code" in body && typeof body.code === "string") {
    const { message, details } = body as Partial<TPzError>;
    return { code: body.code, message: message ?? "", details: details ?? {} };
  }
  const status = isHttpError(error) ? (error.response?.status ?? "none") : undefined;
  const code = status === "none" ? "network" : status === 404 ? "not_found" : "unknown";
  return { code, message: "", details: {} };
};

/** Where a file was asked for, the refusal comes as a file too. Reads it back as our error. */
export const readRefusal = async (error: unknown): Promise<TPzError> => {
  if (isHttpError(error) && error.response?.data instanceof Blob) {
    try {
      error.response.data = JSON.parse(await error.response.data.text());
    } catch {
      // Not our error body, so `toPzError` calls it "unknown".
      error.response.data = undefined;
    }
  }
  return toPzError(error);
};

/**
 * Base class for our services. Addresses are relative to /api/pz, and calls throw a `TPzError`. An address of Plane
 * that our server answers is written in full, from "/api/" on.
 */
export class PzApiService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  protected async call<T>(
    method: "get" | "post" | "put" | "patch" | "delete",
    path: string,
    data?: object,
    config: HttpConfig = {}
  ): Promise<T> {
    try {
      const url = path.startsWith("/api/") ? path : `/api/pz${path}`;
      const response = await this.request({ ...config, method, url, data });
      return response.data as T;
    } catch (error) {
      throw await readRefusal(error);
    }
  }
}
