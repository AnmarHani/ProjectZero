// SPDX-License-Identifier: AGPL-3.0-only

import type { TMe } from "@/projectzero/services/me.service";

export type TDepartment = TMe["departments"][number];

/** The departments whose request types this person may change. Being a member is not enough. */
export const managedDepartments = (me: TMe | undefined): TDepartment[] =>
  me?.departments.filter(({ id }) => me.permissions.departments[id]?.includes("dept.types.manage")) ?? [];
