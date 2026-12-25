// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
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
import { useTranslation } from "@plane/i18n";
import { FillBar } from "@/projectzero/ai/fill-bar";
import { useFill } from "@/projectzero/ai/use-fill";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { placeService } from "@/projectzero/services/place.service";
import type { TFolder } from "@/projectzero/services/place.service";
import { useReloadAccess } from "@/projectzero/store/use-access";

type Props = {
  /** Where a new one is made. */
  departmentId?: string;
  /** The one to rename. Without it, a new one is made. */
  folder?: TFolder;
  onClose: () => void;
  /** Called after it was saved, before it closes. */
  onSaved?: () => void;
};

export function FolderForm({ departmentId, folder, onClose, onSaved }: Props) {
  const { t } = useTranslation();
  const reloadAccess = useReloadAccess();
  const [names, setNames] = useState({ en: folder?.name.en ?? "", ar: folder?.name.ar ?? "" });
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);
  const fill = useFill([{ key: "name", about: "folder", ...names }], (_key, side, text) =>
    setNames((now) => ({ ...now, [side]: text }))
  );

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    if (!name.en && !name.ar) {
      setError(t("pz-common:name.needed"));
      return;
    }
    setIsSaving(true);
    try {
      await (folder ? placeService.renameFolder(folder.id, name) : placeService.createFolder(departmentId, name));
      await reloadAccess();
      onSaved?.();
      onClose();
    } catch (refusal) {
      setError((refusal as TPzError).message || t("pz-common:try_again"));
      setIsSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <form onSubmit={(event) => void submit(event)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t(`pz-places:folder.${folder ? "rename" : "new"}`)}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4">
                <FillBar fill={fill} />
                <NameFields
                  value={names}
                  proposed={fill.proposedOf("name")}
                  onChange={(value) => {
                    setNames(value);
                    setError(undefined);
                  }}
                  error={error}
                />
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button variant="secondary" size="md" stretch="auto" onClick={onClose} label={t("common.cancel")} />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={isSaving}
              label={folder ? t("save") : t("pz-places:folder.create")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
