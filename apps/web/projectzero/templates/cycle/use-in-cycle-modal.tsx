// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { observer } from "mobx-react";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useUser } from "@/hooks/store/user";
import { useTree } from "@/projectzero/places/use-tree";
import type { TTemplate } from "@/projectzero/services/template.service";
import { TemplateChip } from "../from-template";
import { templateProjects } from "../groups";

type Props = {
  projectId: string | null;
  template: TTemplate | null;
  onProject?: (id: string) => void;
  onChoose: (template: TTemplate | null) => void;
  disabled: boolean;
};

/** Plane's form already supplies the project picker until the template panel replaces it. */
export const UseInCycleModal = observer(function UseInCycleModal({ onProject, ...props }: Props) {
  const { tree } = useTree();
  const { projectsWithCreatePermissions } = useUser();
  const allowed = templateProjects("cycle", tree, projectsWithCreatePermissions);
  const project = props.projectId && allowed.has(props.projectId) ? props.projectId : null;
  if (!props.template && !project) return null;
  return (
    <>
      {props.template && (
        <ProjectSelect
          value={project}
          onChange={(id) => {
            if (id) onProject?.(id);
          }}
          multiple={false}
          variant="pill-sm"
          filterOption={(id) => allowed.has(id)}
          disabled={props.disabled}
        />
      )}
      <TemplateChip {...props} kind="cycle" projectId={project} />
    </>
  );
});
