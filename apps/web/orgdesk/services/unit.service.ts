// SPDX-License-Identifier: AGPL-3.0-only

import type { TPlace, TPlaceType } from "./access.service";
import type { TName } from "./me.service";
import { OdApiService } from "./od-api.service";

/** A department and a group are both a name with members. Only a department has a code. */
export type TUnitKind = "departments" | "groups";
export type TUnit = { id: string; name: TName; code?: string; member_count: number };
export type TUnitValues = { name: Omit<TName, "label">; code?: string };
export type TUnitMember = { id: string; display_name: string };

/** Where a group is used. Places whose names the reader may not know are only counted, by kind. */
export type TGroupUsage = {
  uses: { kind: string; place: TPlace; label: string; role?: string }[];
  hidden: Partial<Record<TPlaceType, number>>;
};

type TPage<T> = { results: T[] };

class UnitService extends OdApiService {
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

  groupUsage = (id: string) => this.call<TGroupUsage>("get", `/groups/${id}/usage/`);
}

export const unitService = new UnitService();
