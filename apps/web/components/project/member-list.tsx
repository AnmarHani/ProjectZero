/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n";
// hooks
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
// ORGDESK-PATCH(WS6) begin
import { PeopleAndRolesPanel } from "@/orgdesk/access/people-and-roles";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
// ORGDESK-PATCH(WS6) end

type TProjectMemberListProps = {
  projectId: string;
  workspaceSlug: string;
};

export const ProjectMemberList = observer(function ProjectMemberList(props: TProjectMemberListProps) {
  const { projectId, workspaceSlug } = props;
  const { t } = useTranslation();
  const { getProjectById } = useProject();
  const {
    project: { fetchProjectMembers },
  } = useMember();
  const { peopleAndRoles } = useOrgdesk();
  const project = getProjectById(projectId);

  // ORGDESK-PATCH(WS6): one "People and roles" view replaces Plane's project Members table and dialogs
  return (
    <section className="flex flex-col gap-3" aria-label={t("od-people-and-roles:menu")}>
      <h2 className="text-body-md-semibold text-primary">{t("od-people-and-roles:menu")}</h2>
      <PeopleAndRolesPanel
        key={`project:${projectId}`}
        target={{ kind: "project", id: projectId, label: project?.name }}
        onOpenPlace={peopleAndRoles.open}
        onChanged={() => fetchProjectMembers(workspaceSlug, projectId, true)}
      />
    </section>
  );
});
