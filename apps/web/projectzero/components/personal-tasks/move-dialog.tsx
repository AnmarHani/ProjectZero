// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "react-router";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { generateWorkItemLink } from "@plane/utils";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { personalTaskService } from "@/projectzero/services/personal-task.service";
import type { TPersonalTask } from "@/projectzero/services/personal-task.service";

type Props = { task: TPersonalTask; onMoved: () => void; onClose: () => void };

/** Asks for the project, and says before the move who will see the task. */
export const MoveDialog = observer(function MoveDialog({ task, onMoved, onClose }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { projectsWithCreatePermissions } = useUser();
  const { getPartialProjectById } = useProject();
  const [projectId, setProjectId] = useState<string | null>(null);
  const [error, setError] = useState<string>();
  const [isMoving, setIsMoving] = useState(false);
  const project = projectId ? getPartialProjectById(projectId) : undefined;

  const move = async () => {
    if (!projectId) return;
    setIsMoving(true);
    setError(undefined);
    try {
      const item = await personalTaskService.move(task.id, projectId);
      const href = generateWorkItemLink({
        workspaceSlug,
        projectId,
        issueId: item.id,
        projectIdentifier: project?.identifier,
        sequenceId: item.sequence_id,
      });
      setToast({
        type: "success",
        title: t("pz-personal:move.moved", { title: task.title, project: project?.name ?? "" }),
        actionItems: [{ label: t("common.view"), href, primary: true }],
      });
      onMoved();
    } catch (refusal) {
      setError((refusal as TPzError).message || t("pz-common:try_again"));
      setIsMoving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-personal:move.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-4 pb-2">
              <ProjectSelect
                value={projectId}
                onChange={setProjectId}
                filterOption={(id) => id in (projectsWithCreatePermissions ?? {})}
                placeholder={t("pz-personal:move.choose")}
                variant="select-lg"
              />
              <Banner
                placement="inline"
                variant="warning"
                title={
                  project ? t("pz-personal:move.who", { project: project.name }) : t("pz-personal:move.who_members")
                }
                description={t(
                  task.remind_at || task.repeat ? "pz-personal:move.for_good_schedule" : "pz-personal:move.for_good"
                )}
              />
              {error && (
                <p role="alert" className="text-body-xs-regular text-danger-primary">
                  {error}
                </p>
              )}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-personal:move.action")}
            disabled={!projectId}
            loading={isMoving}
            onClick={() => void move()}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
});
