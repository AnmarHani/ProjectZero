// SPDX-License-Identifier: AGPL-3.0-only

import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { useRoles } from "@/projectzero/access/use-roles";
import { FieldFrame, pickerLook } from "@/projectzero/fields/inputs/frame";
import type { TRoleRow } from "@/projectzero/services/access.service";

type Props = {
  id: string;
  label: string;
  description?: string;
  /** IDs of roles. None means everyone. */
  value: string[];
  onChange: (roleIds: string[]) => void;
  error?: string;
};

/** The names of the roles that a field is limited to, as one text. */
export const useRoleNames = () => {
  const { t, currentLocale } = useTranslation();
  const roles = useRoles("project");
  return (ids: string[]): string => {
    if (ids.length === 0) return t("pz-field-settings:everyone");
    const names = roles?.filter(({ id }) => ids.includes(id)).map(({ name }) => name.label) ?? [];
    return new Intl.ListFormat(currentLocale, { type: "unit" }).format(names);
  };
};

/** Several roles of a project. */
export function FieldRoleSelect({ id, label, description, value, onChange, error }: Props) {
  const { t } = useTranslation();
  const roles = useRoles("project") ?? [];
  const namesOf = useRoleNames();
  const { variant, className } = pickerLook(false);
  return (
    <FieldFrame compact={false} id={id} label={label} description={description} error={error}>
      <Select<TRoleRow>
        multiple
        value={roles.filter((role) => value.includes(role.id))}
        getValues={() => roles}
        onChange={onChange}
        getOptionValue={(role) => role.id}
        getOptionLabel={({ name }) => name.label}
        placeholder={t("pz-field-settings:everyone")}
        pinSelected={false}
        disabled={roles.length === 0}
      >
        <Select.Trigger<TRoleRow> variant={variant} className={className}>
          <span className="min-w-0 grow truncate text-start">{namesOf(value)}</span>
        </Select.Trigger>
      </Select>
    </FieldFrame>
  );
}
