// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TRequestPage } from "@/projectzero/components/requests/types";
import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { TCounts, TFilter, TRow, TStatus } from "./groups";

export type TPage = TRequestPage<TRow> & { counts: TCounts; statuses: TStatus[] };

class DepartmentRequestsService extends PzApiService {
  list = (id: string, filter: TFilter, type: string | undefined, team: string | undefined, cursor: string) =>
    this.call<TPage>("get", `/departments/${id}/requests/`, undefined, { params: { filter, type, team, cursor } });
}

export const departmentRequests = new DepartmentRequestsService();
