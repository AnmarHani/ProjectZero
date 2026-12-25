// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { portalService } from "@/projectzero/services/portal.service";
import type { TKnownDepartment } from "@/projectzero/services/portal.service";

/** The departments that the person may choose from, asked for only where one can be chosen. */
export const useKnownDepartments = (isWanted = true) => {
  const { data: currentUser } = useUser();
  return useSWR<TKnownDepartment[], TPzError>(
    currentUser && isWanted ? ["pz-known-departments", currentUser.id] : null,
    portalService.departments,
    { revalidateOnFocus: false }
  );
};
