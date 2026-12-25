// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { useTranslation } from "@plane/i18n";
import type { TField } from "@/projectzero/fields/types";

/** A field that the server did not delete at once, and the number of items that have a value of it. */
export type TFieldInUse = { field: TField; count: number };

type Props = { inUse: TFieldInUse | null; onConfirm: (field: TField) => Promise<void>; onClose: () => void };

/** Asked only for a field that has values. Any other one is deleted at once, and can be restored for 30 days. */
export function DeleteFieldDialog({ inUse, onConfirm, onClose }: Props) {
  const { t } = useTranslation();
  const [isDeleting, setIsDeleting] = useState(false);
  const confirm = async () => {
    if (!inUse) return;
    setIsDeleting(true);
    await onConfirm(inUse.field);
    setIsDeleting(false);
    onClose();
  };
  return (
    <ConfirmDialog
      isOpen={!!inUse}
      isSubmitting={isDeleting}
      title={t("pz-field-settings:delete.title", { name: inUse?.field.name.label ?? "" })}
      content={t("pz-field-settings:delete.text", { count: inUse?.count ?? 0 })}
      handleClose={onClose}
      handleSubmit={confirm}
    />
  );
}
