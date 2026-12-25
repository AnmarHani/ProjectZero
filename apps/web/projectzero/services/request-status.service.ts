// SPDX-License-Identifier: AGPL-3.0-only

import type { TRequestStatus } from "@/projectzero/components/requests/types";
import type { TName } from "./me.service";
import { PzApiService } from "./pz-api.service";

/** What a department calls a step of the work on its requests. To the rules it means its `standard` one. */
export type TDepartmentStatus = {
  id: string;
  standard: TRequestStatus;
  /** Every department keeps it. */
  is_system: boolean;
  name: TName;
};

/** Without an ID it is new. */
export type TWantedStatus = { id: string | null; standard: TRequestStatus; name: { en: string; ar: string } };

const ofDepartment = (departmentId: string) => `/departments/${departmentId}/request-statuses/`;

class RequestStatusService extends PzApiService {
  list = (departmentId: string) =>
    this.call<{ results: TDepartmentStatus[] }>("get", ofDepartment(departmentId)).then(({ results }) => results);
  /** All of them, in order. One that is left out is deleted, and `move` says which status its requests get. */
  save = (departmentId: string, statuses: TWantedStatus[], move: Record<string, string> = {}) =>
    this.call<{ results: TDepartmentStatus[] }>("put", ofDepartment(departmentId), { statuses, move }).then(
      ({ results }) => results
    );
}

export const requestStatusService = new RequestStatusService();
