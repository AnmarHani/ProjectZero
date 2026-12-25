/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import {
  Menu,
  MenuCheckboxItem,
  MenuContent,
  MenuGroup,
  MenuLabel,
  MenuTrigger,
} from "@makeplane/propel/components/menu";
import { ChevronDownOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { EUserProjectRoles, EUserWorkspaceRoles } from "@plane/types";

interface IRoleOption {
  value: string;
  label: string;
}

type Props = {
  appliedFilters: string[] | null;
  handleUpdate: (role: string) => void;
  memberType: "project" | "workspace";
  // PROJECTZERO-PATCH(W17): the roles of a project come from our catalogue
  roleOptions?: IRoleOption[];
};

const PROJECT_ROLE_OPTIONS: IRoleOption[] = [
  { value: String(EUserProjectRoles.ADMIN), label: "role_details.admin.title" }, // PROJECTZERO-PATCH(W20)
  { value: String(EUserProjectRoles.MEMBER), label: "role_details.member.title" }, // PROJECTZERO-PATCH(W20)
  { value: String(EUserProjectRoles.GUEST), label: "role_details.guest.title" }, // PROJECTZERO-PATCH(W20)
];

const WORKSPACE_ROLE_OPTIONS: IRoleOption[] = [
  { value: String(EUserWorkspaceRoles.ADMIN), label: "role_details.admin.title" }, // PROJECTZERO-PATCH(W20)
  { value: String(EUserWorkspaceRoles.MEMBER), label: "role_details.member.title" }, // PROJECTZERO-PATCH(W20)
  { value: String(EUserWorkspaceRoles.GUEST), label: "role_details.guest.title" }, // PROJECTZERO-PATCH(W20)
  { value: "suspended", label: "pz-screens:suspended" }, // PROJECTZERO-PATCH(W20)
];

// Dropdown component for member list filters
export const MemberListFiltersDropdown = observer(function MemberListFiltersDropdown(props: Props) {
  const { appliedFilters, handleUpdate, memberType } = props;
  // plane hooks
  const { t } = useTranslation();
  // derived values
  // PROJECTZERO-PATCH(W20) begin
  const planeOptions = memberType === "project" ? PROJECT_ROLE_OPTIONS : WORKSPACE_ROLE_OPTIONS;
  const roleOptions = props.roleOptions ?? planeOptions.map(({ value, label }) => ({ value, label: t(label) }));
  // PROJECTZERO-PATCH(W20) end
  const appliedFiltersCount = appliedFilters?.length ?? 0;
  const appliedFilterSet = new Set(appliedFilters);

  return (
    <Menu>
      <div className="relative w-fit">
        <MenuTrigger
          render={
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("common.filters")}
              icon={<Icon icon={<ChevronDownOutline className="h-3 w-3" />} />}
              iconPosition="end"
            />
          }
        />
        {appliedFiltersCount > 0 && <div className="absolute -top-1 -right-1 h-2 w-2 rounded-full bg-accent-primary" />}
      </div>
      <MenuContent side="bottom" align="start">
        <MenuGroup>
          {/* PROJECTZERO-PATCH(W20) */}
          <MenuLabel meta={appliedFiltersCount > 0 ? String(appliedFiltersCount) : undefined}>
            {t("pz-roles:tabs.roles")}
          </MenuLabel>
          {roleOptions.map((role) => (
            <MenuCheckboxItem
              key={`role-${role.value}`}
              label={role.label}
              checked={appliedFilterSet.has(role.value)}
              onCheckedChange={() => handleUpdate(role.value)}
            />
          ))}
        </MenuGroup>
      </MenuContent>
    </Menu>
  );
});
