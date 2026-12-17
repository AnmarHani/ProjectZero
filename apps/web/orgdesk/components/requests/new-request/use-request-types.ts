// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { portalService } from "@/orgdesk/services/portal.service";

/** The request types that the signed-in person may send, by department. */
export function useRequestTypes() {
  const { data: currentUser } = useUser();
  return useSWR(currentUser ? ["od-portal-types", currentUser.id] : null, () => portalService.types());
}
