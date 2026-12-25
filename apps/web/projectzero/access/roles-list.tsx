// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Badge } from "@makeplane/propel/components/badge";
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
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { SettingsHeading } from "@/components/settings/heading";
import type { TRoleRow } from "@/projectzero/services/access.service";
import { useAccess, useReloadAccess } from "@/projectzero/store/use-access";
import { OrganizationRoles, OwnerBadge } from "./owner/organization-roles";
import { MANAGE_ADMINS, mayManageRole } from "./owner/rules";
import { PermissionList, RoleEditor } from "./role-editor";
import { useRoleCatalogue } from "./use-roles";

/** The built-in roles, from the one that may do most, then those that admins have made. Only the latter can change. */
const BUILT_IN = ["owner", "admin", "manager", "maintainer", "editor", "reader", "resolver", "requester"];

/** The built-in roles and those that admins have made. Only the latter can be changed. */
export function RolesList() {
  const { t } = useTranslation();
  const { can } = useAccess();
  const reloadOwn = useReloadAccess();
  const { data, error, mutate } = useRoleCatalogue();
  const [open, setOpen] = useState<TRoleRow | "new" | null>(null);
  const canManage = can("org.roles.manage");

  const columns: DataTableColumn<TRoleRow>[] = [
    {
      key: "name",
      content: t("name"),
      tdRender: (role) => (
        <button
          type="button"
          onClick={() => setOpen(role)}
          className="max-w-md cursor-pointer truncate rounded-xs text-start text-body-xs-medium text-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
        >
          {role.key === "owner" ? <OwnerBadge /> : <bdi>{role.name.label}</bdi>}
        </button>
      ),
    },
    {
      key: "about",
      content: t("pz-roles:about.title"),
      tdRender: (role) => (
        <span className="text-body-xs-regular whitespace-normal text-secondary">
          {role.key && BUILT_IN.includes(role.key)
            ? t(`pz-roles:about.${role.key}`)
            : t("pz-roles:permissions", { count: role.permissions.length })}
        </span>
      ),
    },
    {
      key: "built_in",
      content: "",
      tdRender: ({ is_builtin }) => is_builtin && <Badge size="sm" variant="neutral" label={t("pz-roles:built_in")} />,
    },
  ];

  if (!data && error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("pz-roles:could_not_load")}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
      />
    );

  const roles = data?.roles ?? [];
  const sorted = [
    ...BUILT_IN.flatMap((key) => roles.filter((role) => role.key === key)),
    ...roles.filter(({ key }) => !key || !BUILT_IN.includes(key)),
  ];
  const isReadOnly =
    open && open !== "new" && (open.is_builtin || !canManage || !mayManageRole(open, can(MANAGE_ADMINS), roles));
  return (
    <div className="flex flex-col gap-4">
      <SettingsHeading
        variant="h5"
        description={t("pz-roles:about_roles")}
        control={
          canManage && (
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-roles:add")}
              onClick={() => setOpen("new")}
            />
          )
        }
      />
      <OrganizationRoles />
      <DataTable columns={columns} data={sorted} keyExtractor={({ id }) => id} isLoading={!data} />
      {open && !isReadOnly && data && (
        <RoleEditor
          role={open === "new" ? undefined : open}
          permissions={data.permissions}
          onSaved={() => Promise.all([mutate(), reloadOwn()])}
          onClose={() => setOpen(null)}
        />
      )}
      {open && open !== "new" && isReadOnly && (
        <Dialog open onOpenChange={(isOpen) => !isOpen && setOpen(null)}>
          <DialogContent size="md">
            <DialogMain>
              <DialogHeader>
                <DialogHeading>
                  <DialogTitle>{open.name.label}</DialogTitle>
                </DialogHeading>
              </DialogHeader>
              <DialogBody>
                <div className="pb-2">
                  {/* In the order of the editor */}
                  <PermissionList
                    keys={data?.permissions.map(({ key }) => key).filter((key) => open.permissions.includes(key)) ?? []}
                  />
                </div>
              </DialogBody>
            </DialogMain>
            <DialogActions>
              <Button variant="secondary" size="md" stretch="auto" label={t("close")} onClick={() => setOpen(null)} />
            </DialogActions>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
