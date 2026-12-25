// SPDX-License-Identifier: AGPL-3.0-only

import { API_BASE_URL } from "@plane/constants";
import type { TDocument, TLanguage } from "@/projectzero/api-reference/types";
import { PzApiService } from "./pz-api.service";

class ApiReferenceService extends PzApiService {
  load = () => this.call<TDocument>("get", "/api-reference/?as=openapi");
  /** Where a browser gets it as a file: for tools, or as one text for an assistant. */
  file = (kind: "openapi" | "text", language: TLanguage) =>
    `${API_BASE_URL}/api/pz/api-reference/?as=${kind}&lang=${language}&download=true`;
}

export const apiReferenceService = new ApiReferenceService();
