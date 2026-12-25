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
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "./dashboard.service";
import type { TDashboard } from "./types";

type Props = { dashboard: TDashboard; onClose: () => void; onRenamed: (dashboard: TDashboard) => void };

/** Both names, because the people it is shared with may read the other language. One is enough. */
export function RenameDialog({ dashboard, onClose, onRenamed }: Props) {
  const { t } = useTranslation();
  const [names, setNames] = useState({ en: dashboard.name.en, ar: dashboard.name.ar });
  const [description, setDescription] = useState(dashboard.description);
  const [nameError, setNameError] = useState<string>();
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    if (!name.en && !name.ar) {
      setNameError(t("pz-common:name.needed"));
      return;
    }
    setIsSaving(true);
    try {
      onRenamed(await dashboardService.rename(dashboard.id, name, description?.trim()));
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
                <DialogTitle>{t("pz-dashboards:rename.title")}</DialogTitle>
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
                {description !== undefined && (
                  <InputField
                    size="lg"
                    orientation="vertical"
                    type="text"
                    maxLength={255}
                    dir="auto"
                    label={t("pz-dashboards:rename.description")}
                    placeholder={t("pz-dashboards:rename.description_hint")}
                    value={description}
                    onChange={(event) => setDescription(event.target.value)}
                  />
                )}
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
              label={t("pz-dashboards:rename.save")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
