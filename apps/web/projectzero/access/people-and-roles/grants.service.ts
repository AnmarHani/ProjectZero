// SPDX-License-Identifier: AGPL-3.0-only

import type { TEntry, TGrantRow, TPeopleAndRoles, TPlace, TRole } from "@/projectzero/services/access.service";
import { toBody } from "@/projectzero/services/access.service";
import { PzApiService } from "@/projectzero/services/pz-api.service";

export type TGrantRole = TRole & { meaning: string };

/**
 * Calls for the "People and roles" window (`GET/POST /api/pz/grants/`, `PATCH/DELETE /api/pz/grants/{id}/`).
 */
class GrantsService extends PzApiService {
  list = (place: TPlace) =>
    this.call<TPeopleAndRoles>("get", `/grants/?place=${encodeURIComponent(JSON.stringify(place))}`);

  /** Those of its roles that the reader may give to a service account there. */
  rolesForAccounts = (place: TPlace) =>
    this.call<TPeopleAndRoles>(
      "get",
      `/grants/?place=${encodeURIComponent(JSON.stringify(place))}&for=service_account`
    ).then(({ roles }) => roles);

  create = (place: TPlace, role: string, entry: TEntry, reason?: string) =>
    this.call<TGrantRow>("post", "/grants/", {
      place,
      role,
      audience: toBody([entry]),
      ...(reason ? { reason } : {}),
    });

  changeRole = (grantId: string, role: string, reason?: string) =>
    this.call<TGrantRow>("patch", `/grants/${grantId}/`, {
      role,
      ...(reason ? { reason } : {}),
    });

  remove = (grantId: string, reason?: string) =>
    this.call<void>("delete", `/grants/${grantId}/`, reason ? { reason } : undefined);
}

export const grantsService = new GrantsService();
