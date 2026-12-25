/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "react-router";
// plane imports
import { useTranslation } from "@plane/i18n";
import { Button } from "@makeplane/propel/components/button";
// components
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";
// hooks
import { ProjectZeroKindSwitch } from "@/projectzero/places/kind-switch"; // PROJECTZERO-PATCH(WS6)
import { useProject } from "@/hooks/store/use-project";
// local imports
import { ArchiveRestoreProjectModal } from "../archive-restore-modal";
import { DeleteProjectModal } from "../delete-project-modal";

type Props = {
  projectId: string;
};

export const GeneralProjectSettingsControlSection = observer(function GeneralProjectSettingsControlSection(
  props: Props
) {
  const { projectId } = props;
  // states
  const [selectProject, setSelectedProject] = useState<string | null>(null);
  const [archiveProject, setArchiveProject] = useState<boolean>(false);
  // params
  const { workspaceSlug } = useParams();
  // store hooks
  const { currentProjectDetails } = useProject();
  // translation
  const { t } = useTranslation();

  if (!currentProjectDetails) return null;

  return (
    <div className="mt-10">
      {workspaceSlug && (
        <ArchiveRestoreProjectModal
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          isOpen={archiveProject}
          onClose={() => setArchiveProject(false)}
          archive
        />
      )}
      <DeleteProjectModal
        project={currentProjectDetails}
        isOpen={Boolean(selectProject)}
        onClose={() => setSelectedProject(null)}
      />
      {/* PROJECTZERO-PATCH(WS6) */}
      {workspaceSlug && <ProjectZeroKindSwitch key={projectId} workspaceSlug={workspaceSlug} projectId={projectId} />}
      <div className="rounded-lg border border-subtle bg-layer-2">
        {/* Project Selector */}
        <SettingsBoxedControlItem
          className="rounded-b-none border-0 border-b"
          title={t("archive")}
          description={t("pz-screens:project.archiving_about")} // PROJECTZERO-PATCH(W20)
          control={
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("archive")}
              onClick={() => setArchiveProject(true)}
            />
          }
        />
        {/* Format Selector */}
        <SettingsBoxedControlItem
          className="rounded-t-none border-0"
          title={t("delete")}
          description={t("pz-screens:project.deleting_about")} // PROJECTZERO-PATCH(W20)
          control={
            <Button
              variant="danger-outline"
              size="sm"
              stretch="auto"
              label={t("delete")}
              onClick={() => setSelectedProject(currentProjectDetails.id ?? null)}
            />
          }
        />
      </div>
    </div>
  );
});
