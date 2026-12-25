// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { DeleteOutline, EditOutline, FolderOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { FolderForm } from "@/projectzero/places/folder-form";
import { useReloadTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { placeService } from "@/projectzero/services/place.service";
import type { TFolder } from "@/projectzero/services/place.service";
import type { TDepartmentSettings } from "@/projectzero/services/unit.service";

type Props = { department: TDepartmentSettings; onChanged: () => void };

/** The folders of one department, to make, rename and delete. Moving what stands in them stays in the
 * sidebar, where it can be dragged. */
export function DepartmentFolders({ department, onChanged }: Props) {
  const { t } = useTranslation();
  const reloadTree = useReloadTree();
  const [form, setForm] = useState<{ folder?: TFolder } | null>(null);
  const [deleting, setDeleting] = useState<TFolder | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const remove = async () => {
    if (!deleting) return;
    setIsDeleting(true);
    try {
      await placeService.deleteFolder(deleting.id);
      onChanged();
      void reloadTree();
    } catch (refusal) {
      // The server keeps a folder that still holds something, and says so.
      const { message } = refusal as TPzError;
      setToast({
        type: "error",
        title: t("pz-places:folder.not_deleted"),
        message: message || t("pz-common:try_again"),
      });
    }
    setIsDeleting(false);
    setDeleting(null);
  };

  return (
    <div className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-units:settings.tabs.folders")}
        description={t("pz-units:settings.folders_about")}
        control={
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-places:folder.new")}
            onClick={() => setForm({})}
          />
        }
      />
      {department.folders.length === 0 ? (
        <EmptyStateCompact
          assetKey="project"
          title={t("pz-units:settings.no_folders")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      ) : (
        <ul className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle">
          {department.folders.map((folder) => (
            <li key={folder.id} className="flex min-h-11 items-center gap-2 ps-4 pe-2">
              <FolderOutline className="size-4 shrink-0 text-tertiary" />
              <span className="min-w-0 flex-1 truncate text-body-xs-medium text-primary">
                <bdi>{folder.name.label}</bdi>
              </span>
              <Menu>
                <MenuTrigger
                  render={
                    <IconButton
                      variant="ghost"
                      size="sm"
                      aria-label={t("pz-units:more", { name: folder.name.label })}
                      icon={<Icon icon={MoreHorizontalOutline} />}
                    />
                  }
                />
                <MenuContent side="bottom" align="end">
                  <MenuItem
                    icon={<Icon icon={EditOutline} />}
                    label={t("pz-places:rename")}
                    onClick={() => setForm({ folder })}
                  />
                  <MenuItem
                    variant="danger"
                    icon={<Icon icon={DeleteOutline} />}
                    label={t("common.actions.delete")}
                    description={t("pz-places:folder.only_empty")}
                    onClick={() => setDeleting(folder)}
                  />
                </MenuContent>
              </Menu>
            </li>
          ))}
        </ul>
      )}
      {form && (
        <FolderForm
          departmentId={department.id}
          folder={form.folder}
          onClose={() => setForm(null)}
          onSaved={onChanged}
        />
      )}
      <ConfirmDialog
        isOpen={!!deleting}
        isSubmitting={isDeleting}
        title={t("pz-places:folder.delete")}
        content={t("pz-places:folder.delete_text", { name: deleting?.name.label ?? "" })}
        primaryButtonText={{ default: t("common.delete"), loading: t("common.deleting") }}
        handleClose={() => setDeleting(null)}
        handleSubmit={remove}
      />
    </div>
  );
}
