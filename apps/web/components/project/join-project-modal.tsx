/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
// types
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
import type { IProject } from "@plane/types";
// ui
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
// hooks
import { useUserPermissions } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import { Sentence } from "@/projectzero/i18n/sentence"; // PROJECTZERO-PATCH(W20)

// type
type TJoinProjectModalProps = {
  isOpen: boolean;
  workspaceSlug: string;
  project: IProject;
  handleClose: () => void;
};

export function JoinProjectModal(props: TJoinProjectModalProps) {
  const { handleClose, isOpen, project, workspaceSlug } = props;
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
  // states
  const [isJoiningLoading, setIsJoiningLoading] = useState(false);
  // store hooks
  const { joinProject } = useUserPermissions();
  // router
  const router = useAppRouter();

  const handleJoin = async () => {
    setIsJoiningLoading(true);

    await joinProject(workspaceSlug, project.id)
      .then(() => {
        router.push(`/${workspaceSlug}/projects/${project.id}/issues`);
        handleClose();
        return;
      })
      .catch(() => {
        console.error("Error joining project");
      })
      .finally(() => {
        setIsJoiningLoading(false);
      });
  };

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!open) handleClose();
      }}
    >
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              {/* PROJECTZERO-PATCH(W20) */}
              <DialogTitle>{t("pz-screens:project.join.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <p>
              {/* PROJECTZERO-PATCH(W20) */}
              <Sentence
                id="pz-screens:project.join.text"
                parts={{ project: <span className="font-semibold break-words">{project?.name}</span> }}
              />
            </p>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          {/* PROJECTZERO-PATCH(W20) */}
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={handleClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t(isJoiningLoading ? "pz-screens:project.join.joining" : "pz-screens:project.join.join")} // PROJECTZERO-PATCH(W20)
            onClick={handleJoin}
            loading={isJoiningLoading}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
