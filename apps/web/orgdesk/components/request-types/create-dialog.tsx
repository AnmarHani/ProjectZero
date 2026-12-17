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
import { IconField } from "@/orgdesk/components/icon-field";
import { NameFields, trimNames } from "@/orgdesk/components/name-fields";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { requestTypeService } from "@/orgdesk/services/request-type.service";
import type { TRequestType } from "./types";

type Props = { departmentId: string; onClose: () => void; onCreated: (type: TRequestType) => void };

const FIRST_ICON: TLogoProps = { in_use: "icon", icon: { name: "inbox", color: "#6d7b8a" } };

export function CreateTypeDialog({ departmentId, onClose, onCreated }: Props) {
  const { t } = useTranslation();
  const [names, setNames] = useState({ en: "", ar: "" });
  const [icon, setIcon] = useState(FIRST_ICON);
  const [nameError, setNameError] = useState<string>();
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    if (!name.en && !name.ar) {
      setNameError(t("od-common:name.needed"));
      return;
    }
    setIsSaving(true);
    try {
      onCreated(await requestTypeService.create(departmentId, { name, icon }));
    } catch (refusal) {
      setError((refusal as TOdError).message || t("od-common:try_again"));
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
                <DialogTitle>{t("od-request-types:new")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4">
                <NameFields
                  value={names}
                  onChange={(value) => {
                    setNames(value);
                    setNameError(undefined);
                  }}
                  error={nameError}
                />
                <IconField label={t("od-request-types:icon")} value={icon} onChange={setIcon} />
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
              label={t("od-request-types:create")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
