/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
// types
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n"; // ORGDESK-PATCH(W20)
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
import { Sentence } from "@/orgdesk/i18n/sentence"; // ORGDESK-PATCH(W20)

// type
type TJoinProjectModalProps = {
  isOpen: boolean;
  workspaceSlug: string;
  project: IProject;
  handleClose: () => void;
};

export function JoinProjectModal(props: TJoinProjectModalProps) {
  const { handleClose, isOpen, project, workspaceSlug } = props;
  const { t } = useTranslation(); // ORGDESK-PATCH(W20)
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
              {/* ORGDESK-PATCH(W20) */}
              <DialogTitle>{t("od-screens:project.join.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <p>
              {/* ORGDESK-PATCH(W20) */}
              <Sentence
                id="od-screens:project.join.text"
                parts={{ project: <span className="font-semibold break-words">{project?.name}</span> }}
              />
            </p>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          {/* ORGDESK-PATCH(W20) */}
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={handleClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t(isJoiningLoading ? "od-screens:project.join.joining" : "od-screens:project.join.join")} // ORGDESK-PATCH(W20)
            onClick={handleJoin}
            loading={isJoiningLoading}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
