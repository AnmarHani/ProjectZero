// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { accessService } from "@/projectzero/services/access.service";
import type { TPlaceType } from "@/projectzero/services/access.service";
import { useAccess } from "@/projectzero/store/use-access";
import { MANAGE_ADMINS, mayManageRole } from "./owner/rules";

/** All roles, the built-in ones and those that admins have made, and what a role can hold. */
export const useRoleCatalogue = () => useSWR("pz-roles", accessService.catalogue);

/** Kind of place -> the kinds that it is or may hold. A role given on a place holds in everything inside it. */
const UNDER: Record<TPlaceType, TPlaceType[]> = {
  organization: ["organization", "department", "folder", "project", "type"],
  department: ["department", "folder", "project", "type"],
  folder: ["folder", "project", "type"],
  project: ["project"],
  type: ["type"],
};
/** On the whole organization only these roles, and those made of their keys, can be given. */
const ON_THE_ORGANIZATION = new Set(["admin", "requester", "reader", "editor"]);

/** The roles that can be given in one kind of place: one of their keys acts there or on something it may hold. */
export const useRoles = (placeType: TPlaceType) => {
  const { data } = useRoleCatalogue();
  const { can } = useAccess();
  const manageAdmins = can(MANAGE_ADMINS);
  if (!data) return undefined;
  const actsOn = new Map(data.permissions.map(({ key, acts_on }) => [key, acts_on]));
  const allowed = new Set(
    data.roles.filter(({ key }) => key && ON_THE_ORGANIZATION.has(key)).flatMap(({ permissions }) => permissions)
  );
  return data.roles.filter(
    (role) =>
      mayManageRole(role, manageAdmins, data.roles) &&
      role.permissions.some((key) => actsOn.get(key)?.some((kind) => UNDER[placeType].includes(kind))) &&
      (placeType !== "organization" || role.permissions.every((key) => allowed.has(key)))
  );
};
