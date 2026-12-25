/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// types
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
import type { IIssueLabel } from "@plane/types";
// ui
import { ConfirmDialog } from "@plane/blocks/dialog";
// hooks
import { useLabel } from "@/hooks/store/use-label";
import { translateLiteral } from "@/projectzero/i18n/literal"; // PROJECTZERO-PATCH(W20)
import { Sentence } from "@/projectzero/i18n/sentence"; // PROJECTZERO-PATCH(W20)

type Props = {
  isOpen: boolean;
  onClose: () => void;
  data: IIssueLabel | null;
};

export const DeleteLabelModal = observer(function DeleteLabelModal(props: Props) {
  const { isOpen, onClose, data } = props;
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
  // router
  const { workspaceSlug, projectId } = useParams();
  // store hooks
  const { deleteLabel } = useLabel();
  // states
  const [isDeleteLoading, setIsDeleteLoading] = useState(false);

  const handleClose = () => {
    onClose();
    setIsDeleteLoading(false);
  };

  const handleDeletion = async () => {
    if (!workspaceSlug || !projectId || !data) return;

    setIsDeleteLoading(true);

    try {
      await deleteLabel(workspaceSlug.toString(), projectId.toString(), data.id);
      handleClose();
    } catch (err) {
      setIsDeleteLoading(false);
      const error =
        err && typeof err === "object" && "error" in err && typeof err.error === "string" && err.error
          ? err.error
          : translateLiteral("Label could not be deleted. Please try again."); // PROJECTZERO-PATCH(W20)
      setToast({
        type: "error",
        title: "Error!",
        message: error,
      });
    }
  };

  return (
    <ConfirmDialog
      handleClose={handleClose}
      handleSubmit={handleDeletion}
      isSubmitting={isDeleteLoading}
      isOpen={isOpen}
      title={t("pz-screens:labels.delete_title")} // PROJECTZERO-PATCH(W20)
      content={
        // PROJECTZERO-PATCH(W20)
        <Sentence
          id="pz-screens:labels.delete_text"
          parts={{ label: <span className="font-medium text-primary">{data?.name}</span> }}
        />
      }
    />
  );
});
