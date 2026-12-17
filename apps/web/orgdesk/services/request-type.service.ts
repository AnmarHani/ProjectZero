// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import type { TDraft, TPeopleList, TRequestType, TTexts, TTypeSummary } from "@/orgdesk/components/request-types/types";
import type { TEntry } from "./access.service";
import { OdApiService } from "./od-api.service";

export type TRequestTypeChange = Partial<{
  name: TTexts;
  icon: TLogoProps;
  draft: TDraft;
  people: Partial<Record<TPeopleList, Pick<TEntry, "kind" | "id">[]>>;
  admins_can_read: boolean;
  /** Asked for when the change gives more access to the person who makes it. */
  reason: string;
}>;

const ofDepartment = (departmentId: string) => `/departments/${departmentId}/request-types/`;
const ofType = (typeId: string) => `/request-types/${typeId}/`;

class RequestTypeService extends OdApiService {
  list = (departmentId: string) =>
    this.call<{ results: TTypeSummary[] }>("get", ofDepartment(departmentId)).then(({ results }) => results);
  create = (departmentId: string, values: { name: TTexts; icon: TLogoProps; folder: string | null }) =>
    this.call<TRequestType>("post", ofDepartment(departmentId), values);
  load = (typeId: string) => this.call<TRequestType>("get", ofType(typeId));
  update = (typeId: string, change: TRequestTypeChange) => this.call<TRequestType>("patch", ofType(typeId), change);
  remove = (typeId: string) => this.call<void>("delete", ofType(typeId));
  publish = (typeId: string, reason?: string) =>
    this.call<TRequestType>("post", `${ofType(typeId)}publish`, { reason });
  retire = (typeId: string) => this.call<TRequestType>("post", `${ofType(typeId)}retire`);
}

export const requestTypeService = new RequestTypeService();
