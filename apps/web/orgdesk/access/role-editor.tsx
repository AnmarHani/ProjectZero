// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxGroupField, CheckboxGroupFieldOption } from "@makeplane/propel/components/checkbox-group-field";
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
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { FillBar } from "@/orgdesk/ai/fill-bar";
import { useFill } from "@/orgdesk/ai/use-fill";
import { NameFields, trimNames } from "@/orgdesk/components/name-fields";
import { useReason } from "@/orgdesk/components/reason-dialog";
import { accessService } from "@/orgdesk/services/access.service";
import type { TPermission, TPlaceType, TRoleRow, TRoleValues } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { NOT_BUILT_YET, textOf } from "./permissions";

type Props = {
  /** The role to change. Without one, a new role is made. */
  role?: TRoleRow;
  permissions: TPermission[];
  onSaved: () => Promise<unknown>;
  onClose: () => void;
};

export const PLACE_TYPES: TPlaceType[] = ["organization", "department", "project"];
const LEVELS = [5, 15, 20];

export function RoleEditor({ role, permissions, onSaved, onClose }: Props) {
  const { t } = useTranslation();
  const { withReason, reasonDialog } = useReason();
  const [names, setNames] = useState({ en: role?.name.en ?? "", ar: role?.name.ar ?? "" });
  const [placeType, setPlaceType] = useState<TPlaceType>(role?.place_type ?? "department");
  const [level, setLevel] = useState(role?.tier ?? 15);
  const [chosen, setChosen] = useState<string[]>(role?.permissions ?? []);
  const [errors, setErrors] = useState<{ name?: string; other?: string }>({});
  const [isSaving, setIsSaving] = useState(false);
  const fill = useFill([{ key: "name", about: "role", ...names }], (_key, side, text) =>
    setNames((now) => ({ ...now, [side]: text }))
  );

  const isForProjects = placeType === "project";
  const offered = permissions.filter(({ key, place_type }) => place_type === placeType && !NOT_BUILT_YET.has(key));
  /** What comes with the level cannot be chosen one by one. */
  const byLevel = offered.filter(({ tier }) => tier !== null && tier <= level).map(({ key }) => key);
  const options = offered.filter(({ tier }) => tier === null);
  const held = options.filter(({ key }) => chosen.includes(key)).map(({ key }) => key);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    if (!name.en && !name.ar) return setErrors({ name: t("od-common:name.needed") });
    const values: TRoleValues = {
      name,
      place_type: placeType,
      tier: isForProjects ? level : null,
      // The server adds what the level brings.
      permissions: held,
    };
    setErrors({});
    setIsSaving(true);
    try {
      const saved = await withReason((reason) =>
        role ? accessService.changeRole(role.id, values, reason) : accessService.createRole(values)
      );
      if (saved) {
        await onSaved();
        onClose();
      }
    } catch (refusal) {
      setErrors({ other: (refusal as TOdError).message || t("od-common:try_again") });
    }
    setIsSaving(false);
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <form onSubmit={(event) => void save(event)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t(role ? "od-roles:edit" : "od-roles:add")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-5 pb-2">
                <FillBar fill={fill} />
                <NameFields
                  value={names}
                  proposed={fill.proposedOf("name")}
                  onChange={(value) => {
                    setNames(value);
                    setErrors({ ...errors, name: undefined });
                  }}
                  error={errors.name}
                />
                {!role && (
                  <RadioGroupField<TPlaceType>
                    name="place_type"
                    size="lg"
                    density="compact"
                    orientation="horizontal"
                    label={t("od-roles:where")}
                    value={placeType}
                    onValueChange={setPlaceType}
                  >
                    {PLACE_TYPES.map((type) => (
                      <RadioGroupFieldOption key={type} value={type} label={t(`od-roles:kind.${type}`)} />
                    ))}
                  </RadioGroupField>
                )}
                {isForProjects && (
                  <RadioGroupField<number>
                    name="level"
                    size="lg"
                    density="compact"
                    orientation="horizontal"
                    label={t("od-roles:level")}
                    hint={t("od-roles:level_hint")}
                    value={level}
                    onValueChange={setLevel}
                  >
                    {LEVELS.map((each) => (
                      <RadioGroupFieldOption key={each} value={each} label={t(`od-roles:levels.${each}`)} />
                    ))}
                  </RadioGroupField>
                )}
                {options.length > 0 && (
                  <CheckboxGroupField
                    name="permissions"
                    size="lg"
                    density="compact"
                    label={t("od-roles:can")}
                    value={held}
                    onValueChange={setChosen}
                  >
                    {options.map(({ key }) => (
                      <CheckboxGroupFieldOption key={key} value={key} label={t(textOf(key))} />
                    ))}
                  </CheckboxGroupField>
                )}
                {byLevel.length > 0 && <PermissionList keys={byLevel} />}
                {errors.other && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {errors.other}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button variant="secondary" size="md" stretch="auto" onClick={onClose} label={t("cancel")} />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={isSaving}
              label={t("od-roles:save")}
            />
          </DialogActions>
        </form>
      </DialogContent>
      {reasonDialog}
    </Dialog>
  );
}

/** What a role can do, for one that is not edited here. */
export function PermissionList({ keys }: { keys: string[] }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-2">
      <h3 className="text-body-xs-medium text-primary">{t("od-roles:can")}</h3>
      <ul className="flex list-disc flex-col gap-1.5 ps-5 text-body-xs-regular text-secondary">
        {keys
          .filter((key) => !NOT_BUILT_YET.has(key))
          .map((key) => (
            <li key={key}>{t(textOf(key))}</li>
          ))}
      </ul>
    </div>
  );
}
