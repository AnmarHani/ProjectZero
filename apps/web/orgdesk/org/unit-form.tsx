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
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TUnit, TUnitKind, TUnitValues } from "@/orgdesk/services/unit.service";

type Props = {
  kind: TUnitKind;
  /** The one to rename. Without it, a new one is made. */
  unit?: TUnit;
  onClose: () => void;
  /** Throws a `TOdError` when the server refuses. */
  onSave: (values: TUnitValues) => Promise<void>;
};

type TErrors = { name?: string; code?: string; other?: string };

export function UnitForm({ kind, unit, onClose, onSave }: Props) {
  const { t } = useTranslation();
  const [en, setEn] = useState(unit?.name.en ?? "");
  const [ar, setAr] = useState(unit?.name.ar ?? "");
  const [code, setCode] = useState(unit?.code ?? "");
  const [errors, setErrors] = useState<TErrors>({});
  const [isSaving, setIsSaving] = useState(false);

  const hasCode = kind === "departments";
  const title = t(`od-units:${kind}.${unit ? "rename" : "add"}`);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = { en: en.trim(), ar: ar.trim() };
    const found: TErrors = {};
    if (!name.en && !name.ar) found.name = t("od-units:name_needed");
    if (hasCode && !/^[A-Z0-9]{2,6}$/.test(code)) found.code = t("od-units:code_wrong");
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    setIsSaving(true);
    try {
      await onSave(hasCode && !unit ? { name, code } : { name });
      onClose();
    } catch (error) {
      const { code: reason, message } = error as TOdError;
      const text = message || t("od-units:try_again");
      setErrors(reason === "code_taken" ? { code: text } : { other: text });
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
                <DialogTitle>{title}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4">
                <InputField
                  size="lg"
                  orientation="vertical"
                  type="text"
                  maxLength={255}
                  dir="ltr"
                  label={t("od-units:name_en")}
                  value={en}
                  onChange={(event) => setEn(event.target.value)}
                  error={errors.name}
                />
                <InputField
                  size="lg"
                  orientation="vertical"
                  type="text"
                  maxLength={255}
                  dir="rtl"
                  lang="ar"
                  label={t("od-units:name_ar")}
                  value={ar}
                  onChange={(event) => setAr(event.target.value)}
                />
                {hasCode && (
                  <InputField
                    size="lg"
                    orientation="vertical"
                    type="text"
                    maxLength={6}
                    dir="ltr"
                    disabled={!!unit}
                    label={t("od-units:code")}
                    hint={t(unit ? "od-units:code_fixed" : "od-units:code_hint")}
                    value={code}
                    onChange={(event) => setCode(event.target.value.toUpperCase())}
                    error={errors.code}
                  />
                )}
                {errors.other && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {errors.other}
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
              label={unit ? t("save") : title}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
