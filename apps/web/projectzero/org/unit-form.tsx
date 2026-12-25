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
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { FillBar } from "@/projectzero/ai/fill-bar";
import { useFill } from "@/projectzero/ai/use-fill";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TUnit, TUnitKind, TUnitValues } from "@/projectzero/services/unit.service";
import { editUnitCode, syncUnitCode } from "./unit-code";

type Props = {
  kind: TUnitKind;
  /** The one to rename. Without it, a new one is made. */
  unit?: TUnit;
  owners?: TUnit[];
  canCreateShared?: boolean;
  onClose: () => void;
  /** Throws a `TPzError` when the server refuses. */
  onSave: (values: TUnitValues) => Promise<void>;
};

type TErrors = { name?: string; code?: string; other?: string };

export function UnitForm({ kind, unit, owners = [], canCreateShared = false, onClose, onSave }: Props) {
  const { t } = useTranslation();
  const [owner, setOwner] = useState(canCreateShared ? "" : (owners[0]?.id ?? ""));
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
  const title = t(`pz-units:${kind}.${unit ? "rename" : "add"}`);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    const found: TErrors = {};
    if (!name.en && !name.ar) found.name = t("pz-common:name.needed");
    if (hasCode && !/^[A-Z0-9]{2,6}$/.test(code)) found.code = t("pz-units:code_wrong");
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    setIsSaving(true);
    try {
      await onSave(unit ? { name } : hasCode ? { name, code } : { name, department: owner || null });
      onClose();
    } catch (error) {
      const { code: reason, message } = error as TPzError;
      const text = message || t("pz-common:try_again");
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
                {!hasCode && !unit && (
                  <SelectField
                    size="lg"
                    label={t("pz-teams:owner")}
                    value={owner}
                    onValueChange={(next) => setOwner(next ?? "")}
                    options={[
                      ...(canCreateShared ? [{ value: "", label: t("pz-teams:organization") }] : []),
                      ...owners.map(({ id, name }) => ({ value: id, label: name.label })),
                    ]}
                  />
                )}
                {hasCode && (
                  <InputField
                    size="lg"
                    orientation="vertical"
                    type="text"
                    maxLength={6}
                    dir="ltr"
                    disabled={!!unit}
                    label={t("pz-units:code")}
                    hint={t(unit ? "pz-units:code_fixed" : "pz-units:code_hint")}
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
