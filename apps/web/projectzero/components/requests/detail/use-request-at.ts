// SPDX-License-Identifier: AGPL-3.0-only

import { useProject } from "@/hooks/store/use-project";
import { useRequest } from "./use-request";
import { whichItem } from "./which-item";

/**
 * The request at an item address. `isPlane`: the address is Plane's, or there is no request there that this person may
 * open, and then Plane answers. The page and its header both ask, for one call.
 */
export function useRequestAt(workItem: string) {
  const { isInitializingProjects, fetchStatus, joinedProjectIds, getProjectById } = useProject();
  const codes = joinedProjectIds.map((id) => getProjectById(id)?.identifier ?? "");
  const isPlane = whichItem(workItem.split("-")[0], codes) === "plane";
  const areProjectsKnown = !!fetchStatus || !isInitializingProjects;
  const { isMissing, ...answer } = useRequest(!isPlane && areProjectsKnown ? workItem : undefined);
  return { isPlane: isPlane || isMissing, ...answer };
}
