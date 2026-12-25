// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { MenuItem } from "@makeplane/propel/components/menu";
import { DeleteOutline, EditOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { PeopleAndRolesMenuItem, useCanOpenPeopleAndRoles } from "@/projectzero/access/people-and-roles";
import { FolderForm } from "@/projectzero/places/folder-form";
import { MoveItems } from "@/projectzero/places/move-items";
import { useReloadTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { placeService } from "@/projectzero/services/place.service";
import type { TFolder, TNode } from "@/projectzero/services/place.service";
import { PlaceMenu } from "./place-menu";
import { useCloseOnPhone } from "./use-close-on-phone";

/** The three dots of a folder, for whoever may change it. */
export function FolderMenu({ node, departmentId }: { node: TNode; departmentId?: string }) {
  const { t } = useTranslation();
  const reloadTree = useReloadTree();
  const closeOnPhone = useCloseOnPhone();
  const target = { kind: "folder" as const, id: node.id, label: node.label };
  const canAccess = useCanOpenPeopleAndRoles(target);
  const [renaming, setRenaming] = useState<TFolder | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const refuse = (title: string, refusal: unknown) =>
    setToast({ type: "error", title: t(title), message: (refusal as TPzError).message || t("pz-common:try_again") });

  // The tree has the name in one language only.
  const rename = () =>
    placeService
      .folder(node.id)
      .then(setRenaming)
      .catch((refusal) => refuse("pz-places:folder.could_not_open", refusal));

  const remove = async () => {
    setIsSubmitting(true);
    try {
      await placeService.deleteFolder(node.id);
      await reloadTree();
    } catch (refusal) {
      refuse("pz-places:folder.not_deleted", refusal);
      setIsDeleting(false);
    }
    setIsSubmitting(false);
  };

  const canRename = node.can.includes("rename");
  if (!canRename && !canAccess) return null;
  const isEmpty = !node.children?.length;
  return (
    <>
      <PlaceMenu name={node.label}>
        <PeopleAndRolesMenuItem target={target} onOpen={closeOnPhone} />
        {canRename && (
          <>
            <MenuItem icon={<Icon icon={EditOutline} />} label={t("pz-places:rename")} onClick={() => void rename()} />
            <MoveItems id={node.id} />
            <MenuItem
              variant="danger"
              icon={<Icon icon={DeleteOutline} />}
              label={t("common.actions.delete")}
              description={isEmpty ? undefined : t("pz-places:folder.only_empty")}
              disabled={!isEmpty}
              onClick={() => setIsDeleting(true)}
            />
          </>
        )}
      </PlaceMenu>
      {renaming && <FolderForm departmentId={departmentId} folder={renaming} onClose={() => setRenaming(null)} />}
      <ConfirmDialog
        isOpen={isDeleting}
        isSubmitting={isSubmitting}
        title={t("pz-places:folder.delete")}
        content={t("pz-places:folder.delete_text", { name: node.label })}
        primaryButtonText={{ default: t("common.delete"), loading: t("common.deleting") }}
        handleClose={() => setIsDeleting(false)}
        handleSubmit={remove}
      />
    </>
  );
}
