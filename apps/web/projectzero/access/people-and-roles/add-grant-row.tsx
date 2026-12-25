// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ProjectZeroAudiencePicker } from "@/projectzero/components/audience-picker";
import type { TEntry, TPlaceType } from "@/projectzero/services/access.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { unitService } from "@/projectzero/services/unit.service";
import { useAccess } from "@/projectzero/store/use-access";
import { grantsService } from "./grants.service";
import type { TGrantRole } from "./grants.service";
import { GrantRoleSelect } from "./grant-role-select";
import { defaultAddToDepartment, defaultRoleId, placeOf, refusalMessage } from "./helpers";
import type { TPlaceTarget } from "./helpers";

type Props = {
  target: TPlaceTarget;
  placeKind: TPlaceType;
  roles: TGrantRole[];
  compact?: boolean;
  withReason: <T>(call: (reason?: string) => Promise<T>) => Promise<T | null>;
  onAdded: () => Promise<unknown>;
};

/** Add row: audience picker (person, team, department, everyone), role select, Add button, and the chosen role's meaning. */
export function AddGrantRow({ target, placeKind, roles, compact, withReason, onAdded }: Props) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const { mutate: mutateAll } = useSWRConfig();
  const [entries, setEntries] = useState<TEntry[]>([]);
  const [chosenRoleId, setChosenRoleId] = useState<string | null>(() => defaultRoleId(roles));
  const [addToDeptOverride, setAddToDeptOverride] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [memberWarning, setMemberWarning] = useState<string | null>(null);
  const [isAdding, setIsAdding] = useState(false);

  const selectedRole =
    roles.find(({ id }) => id === chosenRoleId) ?? roles.find(({ key }) => key === "reader") ?? roles[0];
  const roleId = selectedRole?.id ?? null;
  const place = placeOf(target);
  const departmentId = placeKind === "department" && target.id ? target.id : null;
  const showAdminNamedHint = selectedRole?.key === "admin" && entries.some(({ kind }) => kind !== "person");
  const canManageDeptMembers =
    !!departmentId &&
    (can("org.departments.manage", "organization") || can("dept.members.manage", { department: departmentId }));
  const showAddToDept = canManageDeptMembers && entries.some(({ kind }) => kind === "person");
  const addToDept = addToDeptOverride ?? defaultAddToDepartment(selectedRole?.key);

  const revalidateDepartment = async (deptId: string) => {
    await mutateAll(
      (key) =>
        Array.isArray(key) &&
        ((key[0] === "pz-unit-members" && key[1] === "departments" && key[2] === deptId) ||
          (key[0] === "pz-units" && key[1] === "departments") ||
          (key[0] === "pz-department-settings" && key[1] === deptId) ||
          key[0] === "pz-audience-options")
    );
  };

  const add = async () => {
    if (!roleId || entries.length === 0 || showAdminNamedHint) return;
    setIsAdding(true);
    setError(null);
    setMemberWarning(null);
    const left = [...entries];
    const addedPeople: { id: string; reason?: string }[] = [];
    try {
      while (left.length > 0) {
        const current = left[0];
        let usedReason: string | undefined;
        // Send one grant per audience entry so each row can be changed or removed on its own, and refusals leave only the failed entry.
        // oxlint-disable-next-line no-await-in-loop
        const saved = await withReason((reason) => {
          usedReason = reason;
          return grantsService.create(place, roleId, current, reason).then(() => true);
        });
        if (!saved) break;
        if (current.kind === "person" && current.id) addedPeople.push({ id: current.id, reason: usedReason });
        left.shift();
      }
    } catch (refusal) {
      setError(
        refusalMessage(refusal as TPzError, t("pz-people-and-roles:add.failed"), t, (permissions) =>
          t("pz-people-and-roles:missing_permissions", { permissions })
        )
      );
    }

    if (showAddToDept && addToDept && departmentId && addedPeople.length > 0) {
      const warnings: string[] = [];
      for (const person of addedPeople) {
        try {
          // oxlint-disable-next-line no-await-in-loop
          await unitService.addMember("departments", departmentId, person.id, person.reason);
        } catch (refusal) {
          const reason = (refusal as TPzError).message || t("pz-common:try_again");
          warnings.push(t("pz-people-and-roles:add.member_failed", { reason }));
        }
      }
      if (warnings.length > 0) setMemberWarning(warnings.join(" "));
      await revalidateDepartment(departmentId);
    }

    if (left.length < entries.length) await onAdded();
    setEntries(left);
    setIsAdding(false);
  };

  if (roles.length === 0) return null;

  return (
    <div className="flex flex-col gap-2">
      <div className={cn("flex flex-col gap-2", !compact && "sm:flex-row sm:items-end")}>
        <div className="min-w-0 flex-1">
          <ProjectZeroAudiencePicker
            label={t("pz-people-and-roles:add.who")}
            kinds={["person", "team", "department", "everyone"]}
            value={entries}
            onChange={(next) => {
              setEntries(next);
              if (error) setError(null);
            }}
            disabled={isAdding}
          />
        </div>
        <div className="flex items-end gap-2">
          <div className={cn("flex min-w-0 flex-1 flex-col gap-1.5", !compact && "sm:w-44 sm:flex-none")}>
            <span className="text-body-xs-medium text-primary">{t("pz-people-and-roles:add.role")}</span>
            <GrantRoleSelect
              roles={roles}
              value={roleId}
              onChange={(next) => {
                setChosenRoleId(next);
                if (error) setError(null);
              }}
              variant="select-md"
              showDescriptions
              disabled={isAdding}
            />
          </div>
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-people-and-roles:add.button")}
            disabled={entries.length === 0 || !roleId || showAdminNamedHint}
            loading={isAdding}
            onClick={() => void add()}
          />
        </div>
      </div>

      {showAddToDept && (
        <div className="-ms-2">
          <CheckboxField
            size="md"
            label={t("pz-people-and-roles:add.also_add_member")}
            checked={addToDept}
            disabled={isAdding}
            onCheckedChange={(checked) => setAddToDeptOverride(!!checked)}
          />
        </div>
      )}

      {error && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {error}
        </p>
      )}
      {memberWarning && (
        <p role="alert" className="text-body-xs-regular text-warning-primary">
          {memberWarning}
        </p>
      )}
      {!error && showAdminNamedHint && (
        <p className="text-body-xs-regular text-warning-primary">{t("pz-people-and-roles:add.admin_named_only")}</p>
      )}

      {selectedRole && (
        <div className="flex flex-col gap-0.5 text-body-xs-regular text-secondary">
          <p className="[unicode-bidi:isolate]">
            <span className="font-medium text-primary">
              <bdi>{selectedRole.name.label}</bdi>
            </span>
            {": "}
            <bdi>{selectedRole.meaning}</bdi>
          </p>
          {placeKind === "type" && <p className="text-tertiary">{t("pz-people-and-roles:add.approver_hint")}</p>}
        </div>
      )}
    </div>
  );
}
