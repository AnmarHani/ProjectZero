// SPDX-License-Identifier: AGPL-3.0-only

import type { TPlace, TPlaceType } from "./access.service";
import type { TName } from "./me.service";
import { PzApiService } from "./pz-api.service";
import type { TFolder } from "./place.service";

/** A department and a team are both a name with members. Only a department has a code. */
export type TUnitKind = "departments" | "teams";
export type TUnit = {
  id: string;
  name: TName;
  code?: string;
  member_count: number;
  /** A team's: its department, or null for a team of the organization, and who leads it. */
  department?: { id: string; code: string; name: TName } | null;
  waiting?: number;
  leads?: { id: string; display_name: string }[];
};
export type TUnitValues = { name: Omit<TName, "label">; code?: string; department?: string | null };
export type TUnitMember = { id: string; display_name: string };

/** Where a team is used. Places whose names the reader may not know are only counted, by kind. */
export type TTeamUsage = {
  uses: { kind: string; place: TPlace; label: string; role?: string }[];
  hidden: Partial<Record<TPlaceType, number>>;
};

/** A department's settings page. `can` says what the reader may change there; `folders` comes only to who
 * runs the department, as in the sidebar's tree. */
export type TDepartmentSettings = TUnit & {
  code: string;
  can: ("rename" | "members" | "roles" | "folders")[];
  folders: TFolder[];
};

type TPage<T> = { results: T[] };

class UnitService extends PzApiService {
  list = (kind: TUnitKind) => this.call<TPage<TUnit>>("get", `/${kind}/`).then(({ results }) => results);
  create = (kind: TUnitKind, values: TUnitValues) => this.call<TUnit>("post", `/${kind}/`, values);
  rename = (kind: TUnitKind, id: string, name: TUnitValues["name"]) =>
    this.call<TUnit>("patch", `/${kind}/${id}/`, { name });
  remove = (kind: TUnitKind, id: string) => this.call<void>("delete", `/${kind}/${id}/`);

  members = (kind: TUnitKind, id: string) =>
    this.call<TPage<TUnitMember>>("get", `/${kind}/${id}/members/`).then(({ results }) => results);
  addMember = (kind: TUnitKind, id: string, person: string, reason?: string) =>
    this.call<void>("post", `/${kind}/${id}/members/`, { person, reason });
  removeMember = (kind: TUnitKind, id: string, person: string, reason?: string) =>
    this.call<void>("delete", `/${kind}/${id}/members/`, { person, reason });

  department = (id: string) => this.call<TDepartmentSettings>("get", `/departments/${id}/`);

  teamUsage = (id: string, rolesOnly = false) =>
    this.call<TTeamUsage>("get", `/teams/${id}/usage/`, undefined, rolesOnly ? { params: { roles: 1 } } : {});
}

export const unitService = new UnitService();
