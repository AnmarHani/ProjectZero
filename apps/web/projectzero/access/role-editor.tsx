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
import { useTranslation } from "@plane/i18n";
import { FillBar } from "@/projectzero/ai/fill-bar";
import { useFill } from "@/projectzero/ai/use-fill";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import { useReason } from "@/projectzero/components/reason-dialog";
import { accessService } from "@/projectzero/services/access.service";
import type { TPermission, TPlaceType, TRoleRow, TRoleValues } from "@/projectzero/services/access.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { MANAGE_ADMINS } from "./owner/rules";
import { NOT_BUILT_YET, textOf } from "./permissions";

type Props = {
  /** The role to change. Without one, a new role is made. */
  role?: TRoleRow;
  permissions: TPermission[];
  onSaved: () => Promise<unknown>;
  onClose: () => void;
};

/** The keys of a role are offered by the first kind of place where they act, from the top down. */
const GROUPS: TPlaceType[] = ["organization", "department", "type", "project"];

export function RoleEditor({ role, permissions, onSaved, onClose }: Props) {
  const { t } = useTranslation();
  const { withReason, reasonDialog } = useReason();
  const [names, setNames] = useState({ en: role?.name.en ?? "", ar: role?.name.ar ?? "" });
  const [chosen, setChosen] = useState<string[]>(role?.permissions ?? []);
  const [errors, setErrors] = useState<{ name?: string; other?: string }>({});
  const [isSaving, setIsSaving] = useState(false);
  const fill = useFill([{ key: "name", about: "role", ...names }], (_key, side, text) =>
    setNames((now) => ({ ...now, [side]: text }))
  );

  const offered = permissions.filter(({ key }) => key !== MANAGE_ADMINS && !NOT_BUILT_YET.has(key));
  const groups = GROUPS.map((kind) => ({
    kind,
    options: offered.filter(({ acts_on }) => GROUPS.find((first) => acts_on.includes(first)) === kind),
  })).filter(({ options }) => options.length > 0);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    if (!name.en && !name.ar) return setErrors({ name: t("pz-common:name.needed") });
    // The level in Plane's projects follows from the keys, on the server.
    // Keys that the screens leave out stay as they are.
    const values: TRoleValues = { name, permissions: chosen };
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
      setErrors({ other: (refusal as TPzError).message || t("pz-common:try_again") });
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
                <DialogTitle>{t(role ? "pz-roles:edit" : "pz-roles:add")}</DialogTitle>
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
                <p className="text-body-xs-regular text-secondary">{t("pz-roles:flows_down")}</p>
                {groups.map(({ kind, options }) => (
                  <CheckboxGroupField
                    key={kind}
                    name={`permissions-${kind}`}
                    size="lg"
                    density="compact"
                    label={t(`pz-roles:can_in.${kind}`)}
                    value={chosen.filter((key) => options.some((each) => each.key === key))}
                    onValueChange={(value) =>
                      setChosen([...chosen.filter((key) => !options.some((each) => each.key === key)), ...value])
                    }
                  >
                    {options.map(({ key }) => (
                      <CheckboxGroupFieldOption key={key} value={key} label={t(textOf(key))} />
                    ))}
                  </CheckboxGroupField>
                ))}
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
              label={t("pz-roles:save")}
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
      <h3 className="text-body-xs-medium text-primary">{t("pz-roles:can")}</h3>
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
