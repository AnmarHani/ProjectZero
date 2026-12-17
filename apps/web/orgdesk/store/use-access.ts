// SPDX-License-Identifier: AGPL-3.0-only

import useSWR, { useSWRConfig } from "swr";
import { useUser } from "@/hooks/store/user";
import { meService } from "@/orgdesk/services/me.service";

type TPlace = "organization" | { department: string } | { project: string };

/** What the signed-in person may do, read once and again when they come back to the window. */
export const useAccess = () => {
  const { data: currentUser } = useUser();
  const { data: me, isLoading } = useSWR(currentUser ? ["od-me", currentUser.id] : null, meService.load, {
    revalidateIfStale: false,
  });

  const can = (permission: string, place: TPlace = "organization"): boolean => {
    if (!me) return false;
    const { organization, departments, projects } = me.permissions;
    if (place === "organization") return organization.includes(permission);
    const held = "department" in place ? departments[place.department] : projects[place.project];
    return !!held?.includes(permission);
  };

  return { me, isLoading, can };
};

/** After a change that may have given the signed-in person something or taken it away. */
export const useReloadAccess = () => {
  const { mutate } = useSWRConfig();
  return () => mutate((key) => Array.isArray(key) && key[0] === "od-me");
};
