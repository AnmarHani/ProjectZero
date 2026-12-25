// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import useSWR from "swr";
import { buildTree } from "@plane/utils";
import { useLabel } from "@/hooks/store/use-label";
import { projectOrder, projectRead, type TProjectLabel } from "./project-labels";

type ProjectRead = {
  shared: Map<string, TProjectLabel>;
  removed: Set<string>;
};

export function useSettingsLabels(workspace: string | undefined, project: string | undefined) {
  const labels = useLabel();
  const stored = labels.projectLabels;
  // Workspace-wide labels omit the source. Wait for the project read before offering edit controls.
  const { data, error, mutate } = useSWR<ProjectRead>(
    workspace && project ? ["pz-project-labels", workspace, project] : null,
    async () => {
      // Plane merges the response into its store. Exclude deleted rows, keeping local additions made since the read.
      const before = labels.projectLabels ?? [];
      const rows: TProjectLabel[] = await labels.fetchProjectLabels(workspace!, project!);
      return projectRead(before, rows);
    }
  );
  const projectLabels = useMemo(() => {
    if (!data || !stored) return;
    return projectOrder(stored.filter((row) => !data.removed.has(row.id)).map((row) => data.shared.get(row.id) ?? row));
  }, [data, stored]);
  const projectLabelsTree = useMemo(() => projectLabels && buildTree(projectLabels), [projectLabels]);
  return { projectLabels, projectLabelsTree, error, retry: () => void mutate() };
}
