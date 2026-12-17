// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useMember } from "@/hooks/store/use-member";
import { accessService } from "@/orgdesk/services/access.service";
import { useAccess } from "@/orgdesk/store/use-access";

/** Who has which role in a project and why. Where a role comes from is told only to those who decide about access. */
export const useProjectAccess = (workspaceSlug: string, projectId: string) => {
  const { can } = useAccess();
  const {
    project: { fetchProjectMembers },
  } = useMember();
  const { data, error, mutate } = useSWR(["od-project-access", projectId], () =>
    accessService.projectAccess(workspaceSlug, projectId)
  );
  const rowOf = (userId: string) => data?.results.find(({ member }) => member === userId);

  return {
    decides: can("project.access.grant", { project: projectId }) || can("org.access.manage"),
    rowOf,
    /** Only a role that the person has by name can be changed or taken away here. */
    isByName: (userId: string) => !!rowOf(userId)?.od.via.some(({ kind }) => kind === "person"),
    audiences: data?.audiences,
    error,
    /** Plane keeps its own copy of the members, for every field that offers people. */
    reload: async () => {
      await Promise.all([mutate(), fetchProjectMembers(workspaceSlug, projectId, true)]);
    },
  };
};
