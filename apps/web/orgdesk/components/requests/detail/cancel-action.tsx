// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { useTranslation } from "@plane/i18n";
import { requestService } from "@/orgdesk/services/request.service";
import type { TRequestDialogProps } from "./actions";
import { useRequestCommand } from "./use-request";

export function CancelDialog({ request, onClose }: TRequestDialogProps) {
  const { t } = useTranslation();
  const command = useRequestCommand();
  const [isSubmitting, setIsSubmitting] = useState(false);

  const cancel = async () => {
    setIsSubmitting(true);
    await command(() => requestService.cancel(request.id));
    onClose();
  };

  return (
    <ConfirmDialog
      isOpen
      isSubmitting={isSubmitting}
      title={t("od-requests:cancel.action")}
      content={t("od-requests:cancel.text")}
      primaryButtonText={{ default: t("od-requests:cancel.action"), loading: t("common.cancelling") }}
      secondaryButtonText={t("od-requests:cancel.keep")}
      handleClose={onClose}
      handleSubmit={cancel}
    />
  );
}
