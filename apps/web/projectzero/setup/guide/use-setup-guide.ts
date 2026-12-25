// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { setupService } from "@/projectzero/services/setup.service";
import { useAccess } from "@/projectzero/store/use-access";

/** How far the organization is set up, for who runs it. For everybody else nothing is asked and `data` stays empty. */
export const useSetupGuide = () => {
  const { me, can } = useAccess();
  const isTheirs = can("org.settings.manage");
  const { data, error, mutate } = useSWR(me && isTheirs ? ["pz-setup-guide", me.id] : null, setupService.guide, {
    revalidateOnFocus: false,
  });
  return { data, error, mutate, me, can, isTheirs };
};
