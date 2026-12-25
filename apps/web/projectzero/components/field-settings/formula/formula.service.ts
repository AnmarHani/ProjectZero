// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TFieldValue } from "@/projectzero/fields/types";
import type { TPlace } from "@/projectzero/services/access.service";
import { PzApiService } from "@/projectzero/services/pz-api.service";

export type TFunction = { name: string; signature: string; help: string; example: string };
type TCatalogue = {
  functions: TFunction[];
  built_ins: { key: string; name: string; type: string }[];
};
type TProblem = { from: number; to: number; code: string; message: string };
export type TCheck = {
  ok: boolean;
  errors: TProblem[];
  warnings?: { code: string; message?: string }[];
  result_type: string | null;
  sample_result: { value: TFieldValue; error: string; message: string } | null;
};

class FormulaService extends PzApiService {
  catalogue = () => this.call<TCatalogue>("get", "/formulas/functions/");
  check = (body: { source: string; scope: TPlace; field_id?: string; sample_item?: string }, signal: AbortSignal) =>
    this.call<TCheck>("post", "/formulas/check/", body, { signal });
}

export const formulaService = new FormulaService();
