// SPDX-License-Identifier: AGPL-3.0-only

import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TRole } from "@/projectzero/services/access.service";
import type { TGrantRole } from "./grants.service";

type Props = {
  roles: TGrantRole[];
  value: string | null;
  /** Used when the row already holds a role that the caller cannot assign. */
  currentRole?: TRole;
  onChange: (roleId: string) => void;
  variant: "select-ghost-md" | "select-md";
  triggerClassName?: string;
  placeholder?: string;
  showDescriptions?: boolean;
  disabled?: boolean;
};

/** Plane's Select populated with the roles returned by `GET /api/pz/grants/`. */
export function GrantRoleSelect({
  roles,
  value,
  currentRole,
  onChange,
  variant,
  triggerClassName,
  placeholder,
  showDescriptions,
  disabled,
}: Props) {
  const { t } = useTranslation();
  const chosen = roles.find(({ id }) => id === value) ?? null;
  const label = chosen?.name.label ?? currentRole?.name.label ?? placeholder ?? t("pz-access:grants.choose_role");

  return (
    <Select<TGrantRole>
      getValues={() => roles}
      value={chosen}
      onChange={(roleId) => roleId && onChange(roleId)}
      getOptionValue={({ id }) => id}
      getOptionLabel={({ name }) => name.label}
      getOptionDescription={showDescriptions ? ({ meaning }) => meaning : undefined}
      placeholder={placeholder ?? t("pz-access:grants.choose_role")}
      showSearch={false}
      pinSelected={false}
      disabled={disabled || roles.length === 0}
    >
      <Select.Trigger<TGrantRole> variant={variant} className={triggerClassName ?? "w-full"}>
        <span className="min-w-0 grow truncate text-start">
          <bdi>{label}</bdi>
        </span>
      </Select.Trigger>
    </Select>
  );
}
