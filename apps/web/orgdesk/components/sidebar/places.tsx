// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { SidebarProjectsList } from "@/components/workspace/sidebar/projects-list";
import { useProject } from "@/hooks/store/use-project";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useAccess } from "@/orgdesk/store/use-access";
import { DepartmentRow } from "./department-row";
import { MoreSection } from "./more-section";

/**
 * The sidebar below a person's own pages: the organization by its name, with the departments they are in and then
 * their projects, and "More". Absent for somebody who has nothing there yet and cannot add a project.
 */
export const OrgdeskPlaces = observer(function OrgdeskPlaces() {
  const { currentWorkspace } = useWorkspace();
  const { joinedProjectIds } = useProject();
  const { me, can } = useAccess();

  const departments = me?.departments ?? [];
  if (departments.length === 0 && joinedProjectIds.length === 0 && !can("org.project.create")) return null;

  return (
    <>
      <SidebarProjectsList title={currentWorkspace?.name ?? ""}>
        {departments.map((department) => (
          <DepartmentRow key={department.id} department={department} />
        ))}
      </SidebarProjectsList>
      <MoreSection />
    </>
  );
});
