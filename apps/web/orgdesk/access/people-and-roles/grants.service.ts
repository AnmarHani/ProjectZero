// SPDX-License-Identifier: AGPL-3.0-only

import type { TEntry, TGrantRow, TPeopleAndRoles, TPlace, TRole } from "@/orgdesk/services/access.service";
import { toBody } from "@/orgdesk/services/access.service";
import { OdApiService } from "@/orgdesk/services/od-api.service";

export type TGrantRole = TRole & { meaning: string };

/**
 * Calls for the "People and roles" window (`GET/POST /api/od/grants/`, `PATCH/DELETE /api/od/grants/{id}/`).
 * Kept separate from `access.service.ts` so TK-410 can edit that file without conflicts.
 */
class GrantsService extends OdApiService {
  list = (place: TPlace) =>
    this.call<TPeopleAndRoles>("get", `/grants/?place=${encodeURIComponent(JSON.stringify(place))}`);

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
