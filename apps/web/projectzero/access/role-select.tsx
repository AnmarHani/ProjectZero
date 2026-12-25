// SPDX-License-Identifier: AGPL-3.0-only

import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TPlaceType, TRoleRow } from "@/projectzero/services/access.service";
import { useRoles } from "./use-roles";

type Props = {
  placeType: TPlaceType;
  /** The ID of a role. */
  value: string | null;
  onChange: (roleId: string) => void;
  variant: "select-ghost-md" | "select-md";
  disabled?: boolean;
};

/** Plane's select with our roles. */
export function ProjectZeroRoleSelect({ placeType, value, onChange, variant, disabled }: Props) {
  const { t } = useTranslation();
  const roles = useRoles(placeType);
  const chosen = roles?.find(({ id }) => id === value) ?? null;
  return (
    <Select<TRoleRow>
      getValues={() => roles ?? []}
      value={chosen}
      onChange={(roleId) => roleId && onChange(roleId)}
      getOptionValue={({ id }) => id}
      getOptionLabel={({ name }) => name.label}
      placeholder={t("pz-access:grants.choose_role")}
      showSearch={false}
      pinSelected={false}
      disabled={disabled || !roles}
    >
      <Select.Trigger<TRoleRow> variant={variant} className="w-full">
        <span className="min-w-0 grow truncate text-start">
          {chosen?.name.label ?? t("pz-access:grants.choose_role")}
        </span>
      </Select.Trigger>
    </Select>
  );
}
