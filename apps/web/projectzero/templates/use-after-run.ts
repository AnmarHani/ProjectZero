// SPDX-License-Identifier: AGPL-3.0-only

import { useParams } from "react-router";
import { EIssuesStoreType } from "@plane/types";
import { useCycle } from "@/hooks/store/use-cycle";
import { useIssues } from "@/hooks/store/use-issues";
import { useProject } from "@/hooks/store/use-project";
import { useReloadTree } from "@/projectzero/places/use-tree";
import type { TRun } from "@/projectzero/services/template.service";

const quietly = () => undefined;

/**
 * What Plane's pages read again once a template has made something: the work items of the project that is open, the
 * cycles of the project, or the projects and the sidebar's tree.
 */
export function useAfterRun() {
  const { workspaceSlug = "", projectId: openProject } = useParams();
  const { issues } = useIssues(EIssuesStoreType.PROJECT);
  const { fetchAllCycles } = useCycle();
  const { fetchProjects } = useProject();
  const reloadTree = useReloadTree();

  return (run: TRun) => {
    const slug = String(workspaceSlug);
    if (run.kind === "project") {
      void fetchProjects(slug).catch(quietly);
      void reloadTree();
      return;
    }
    const root = run.instances?.[0]?.root;
    if (!root) return;
    if (root.kind === "work_item" && root.project_id === openProject)
      void issues.fetchIssuesWithExistingPagination(slug, root.project_id, "mutation").catch(quietly);
    if (root.kind === "cycle") void fetchAllCycles(slug, root.project_id).catch(quietly);
  };
}
