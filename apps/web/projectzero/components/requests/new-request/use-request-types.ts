// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { portalService } from "@/projectzero/services/portal.service";

/** The request types that the signed-in person may send, by department. */
export function useRequestTypes() {
  const { data: currentUser } = useUser();
  return useSWR(currentUser ? ["pz-portal-types", currentUser.id] : null, () => portalService.types());
}
