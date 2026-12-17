// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { accessService } from "@/orgdesk/services/access.service";
import { GiveRole } from "./give-role";
import { useProjectAccess } from "./use-project-access";

type Props = { workspaceSlug: string; projectId: string; onClose: () => void };

/** Through Plane's address, because that also sends people the email that they were added. */
export function OrgdeskAddToProject({ workspaceSlug, projectId, onClose }: Props) {
  const { t } = useTranslation();
  const { reload } = useProjectAccess(workspaceSlug, projectId);
  return (
    <GiveRole
      title={t("od-access:project.add")}
      placeType="project"
      give={(entry, role, reason) => accessService.addToProject(workspaceSlug, projectId, entry, role, reason)}
      onGiven={reload}
      onClose={onClose}
    />
  );
}
