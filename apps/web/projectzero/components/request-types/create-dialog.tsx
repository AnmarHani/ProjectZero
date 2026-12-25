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
import type { TLogoProps } from "@plane/types";
import { IconField } from "@/projectzero/components/icon-field";
import { FillBar } from "@/projectzero/ai/fill-bar";
import { useFill } from "@/projectzero/ai/use-fill";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import { useReloadTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestTypeService } from "@/projectzero/services/request-type.service";
import type { TRequestType } from "./types";

type Props = {
  departmentId: string;
  /** Null for a type that stands directly in the department. */
  folderId?: string | null;
  onClose: () => void;
  onCreated: (type: TRequestType) => void;
};

const FIRST_ICON: TLogoProps = { in_use: "icon", icon: { name: "description", color: "#6d7b8a" } };

export function CreateTypeDialog({ departmentId, folderId = null, onClose, onCreated }: Props) {
  const { t } = useTranslation();
  const reloadTree = useReloadTree();
  const [names, setNames] = useState({ en: "", ar: "" });
  const [icon, setIcon] = useState(FIRST_ICON);
  const [nameError, setNameError] = useState<string>();
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);
  const fill = useFill([{ key: "name", about: "request_type", ...names }], (_key, side, text) =>
    setNames((now) => ({ ...now, [side]: text }))
  );

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    if (!name.en && !name.ar) {
      setNameError(t("pz-common:name.needed"));
      return;
    }
    setIsSaving(true);
    try {
      const type = await requestTypeService.create(departmentId, { name, icon, folder: folderId });
      void reloadTree();
      onCreated(type);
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
                <DialogTitle>{t("pz-request-types:new")}</DialogTitle>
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
                    setNameError(undefined);
                  }}
                  error={nameError}
                />
                <IconField label={t("pz-request-types:icon")} value={icon} onChange={setIcon} />
                {error && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {error}
                  </p>
                )}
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
              label={t("pz-request-types:create")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
