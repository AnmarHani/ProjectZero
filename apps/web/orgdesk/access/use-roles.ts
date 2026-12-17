// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { accessService } from "@/orgdesk/services/access.service";
import type { TPlaceType } from "@/orgdesk/services/access.service";

/** All roles, the built-in ones and those that admins have made, and what a role can hold. */
export const useRoleCatalogue = () => useSWR("od-roles", accessService.catalogue);

/** The roles that can be given in one kind of place. */
export const useRoles = (placeType: TPlaceType) => {
  const { data } = useRoleCatalogue();
  return data?.roles.filter(({ place_type }) => place_type === placeType);
};
