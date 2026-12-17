// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { accessService } from "@/orgdesk/services/access.service";
import type { TPlaceType } from "@/orgdesk/services/access.service";

/** The roles that can be given in one kind of place: the built-in ones and those that admins have made. */
export const useRoles = (placeType: TPlaceType) =>
  useSWR(["od-roles", placeType], () => accessService.roles(placeType));
