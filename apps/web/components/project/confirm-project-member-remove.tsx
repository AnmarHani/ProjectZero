/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { WarningTriangleOutline } from "@makeplane/propel/icons";
// types
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n"; // ORGDESK-PATCH(W20)
import type { IUserLite } from "@plane/types";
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
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import { Sentence } from "@/orgdesk/i18n/sentence"; // ORGDESK-PATCH(W20)

type Props = {
  data: Partial<IUserLite>;
  onSubmit: () => Promise<void>;
  isOpen: boolean;
  onClose: () => void;
};

export const ConfirmProjectMemberRemove = observer(function ConfirmProjectMemberRemove(props: Props) {
  const { data, onSubmit, isOpen, onClose } = props;
  const { t } = useTranslation(); // ORGDESK-PATCH(W20)
  // router
  const { projectId } = useParams();
  // states
  const [isDeleteLoading, setIsDeleteLoading] = useState(false);
  // store hooks
  const { data: currentUser } = useUser();
  const { getProjectById } = useProject();

  const handleClose = () => {
    onClose();
    setIsDeleteLoading(false);
  };

  const handleDeletion = async () => {
    setIsDeleteLoading(true);

    await onSubmit();

    handleClose();
  };

  if (!projectId) return <></>;

  const isCurrentUser = currentUser?.id === data?.id;
  const currentProjectDetails = getProjectById(projectId.toString());

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!open) handleClose();
      }}
    >
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <div className="sm:flex sm:items-start">
              <div className="mx-auto flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-danger-subtle sm:mx-0 sm:h-10 sm:w-10">
                <WarningTriangleOutline className="h-6 w-6 text-danger-primary" aria-hidden="true" />
              </div>
              <div className="mt-3 text-center sm:mt-0 sm:ml-4 sm:text-left">
                <DialogHeading>
                  <DialogTitle>
                    {/* ORGDESK-PATCH(W20) */}
                    {isCurrentUser
                      ? t("od-screens:project.leave.title")
                      : t("od-screens:project.remove.title", { person: data?.display_name ?? "" })}
                  </DialogTitle>
                </DialogHeading>
              </div>
            </div>
          </DialogHeader>
          <DialogBody>
            <p className="text-body-xs-regular text-secondary">
              {/* ORGDESK-PATCH(W20) begin */}
              {isCurrentUser ? (
                <Sentence
                  id="od-screens:project.leave.text"
                  parts={{ project: <span className="font-bold">{currentProjectDetails?.name}</span> }}
                />
              ) : (
                <Sentence
                  id="od-screens:project.remove.text"
                  parts={{ person: <span className="font-bold">{data?.display_name}</span> }}
                />
              )}
              {/* ORGDESK-PATCH(W20) end */}
            </p>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          {/* ORGDESK-PATCH(W20) */}
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={handleClose} />
          <Button
            variant="danger"
            size="md"
            stretch="auto"
            label={
              // ORGDESK-PATCH(W20)
              isCurrentUser
                ? t(isDeleteLoading ? "od-screens:project.leave.leaving" : "leave")
                : t(isDeleteLoading ? "od-screens:project.remove.removing" : "remove")
            }
            onClick={handleDeletion}
            loading={isDeleteLoading}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
});
