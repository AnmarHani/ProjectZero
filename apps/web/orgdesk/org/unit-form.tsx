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
import { FillBar } from "@/orgdesk/ai/fill-bar";
import { useFill } from "@/orgdesk/ai/use-fill";
import { NameFields, trimNames } from "@/orgdesk/components/name-fields";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TUnit, TUnitKind, TUnitValues } from "@/orgdesk/services/unit.service";
import { editUnitCode, syncUnitCode } from "./unit-code";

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
  const [names, setNames] = useState({ en: unit?.name.en ?? "", ar: unit?.name.ar ?? "" });
  const [codeState, setCodeState] = useState({ code: unit?.code ?? "", autoSync: !unit });
  const [errors, setErrors] = useState<TErrors>({});
  const [isSaving, setIsSaving] = useState(false);

  const hasCode = kind === "departments";
  const code = codeState.code;
  const about = hasCode ? "department" : "team";
  const fill = useFill([{ key: "name", about, ...names }], (_key, side, text) => {
    setNames((now) => ({ ...now, [side]: text }));
    if (side === "en" && hasCode && !unit) {
      setCodeState((now) => syncUnitCode(now, text));
      setErrors((now) => ({ ...now, code: undefined }));
    }
  });
  const title = t(`od-units:${kind}.${unit ? "rename" : "add"}`);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    const found: TErrors = {};
    if (!name.en && !name.ar) found.name = t("od-common:name.needed");
    if (hasCode && !/^[A-Z0-9]{2,6}$/.test(code)) found.code = t("od-units:code_wrong");
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    setIsSaving(true);
    try {
      await onSave(hasCode && !unit ? { name, code } : { name });
      onClose();
    } catch (error) {
      const { code: reason, message } = error as TOdError;
      const text = message || t("od-common:try_again");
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
                <FillBar fill={fill} />
                <NameFields
                  value={names}
                  proposed={fill.proposedOf("name")}
                  onChange={(value) => {
                    setNames(value);
                    if (hasCode && !unit && value.en !== names.en) {
                      setCodeState((now) => syncUnitCode(now, value.en));
                    }
                    setErrors((now) => ({
                      ...now,
                      name: undefined,
                      ...(hasCode && !unit && codeState.autoSync && value.en !== names.en ? { code: undefined } : {}),
                    }));
                  }}
                  error={errors.name}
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
                    onChange={(event) => {
                      setCodeState(editUnitCode(event.target.value));
                      setErrors((now) => ({ ...now, code: undefined }));
                    }}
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
