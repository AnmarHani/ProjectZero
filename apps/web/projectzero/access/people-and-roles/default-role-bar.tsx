// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { HierarchyOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useAudienceOptions } from "@/projectzero/components/audience-entry";
import type { TGrantRow } from "@/projectzero/services/access.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { grantsService } from "./grants.service";
import type { TGrantRole } from "./grants.service";
import { assignableDefaultRoles, refusalMessage } from "./helpers";

const NONE_VALUE = "__none__";

type TDefaultOption = { id: string; label: string; meaning: string };

type Props = {
  departmentId: string;
  departmentLabel: string;
  defaultGrant: TGrantRow | null;
  roles: TGrantRole[];
  canGive: boolean;
  compact?: boolean;
  withReason: <T>(call: (reason?: string) => Promise<T>) => Promise<T | null>;
  onChanged: () => Promise<unknown>;
};

/**
 * Pinned "Default role for members" bar shown at the top of a department's "People and roles" view.
 * No delete button: switching to "None (no default access)" revokes the default grant cleanly.
 */
export function DefaultRoleBar({
  departmentId,
  departmentLabel,
  defaultGrant,
  roles,
  canGive,
  compact,
  withReason,
  onChanged,
}: Props) {
  const { t } = useTranslation();
  const { data: audienceOptions } = useAudienceOptions();
  const [savingValue, setSavingValue] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const deptOption = audienceOptions?.find(({ kind, id }) => kind === "department" && id === departmentId);
  const detailCount = defaultGrant?.audience[0]?.detail;
  const memberCount =
    typeof detailCount === "number"
      ? detailCount
      : typeof deptOption?.members?.length === "number"
        ? deptOption.members.length
        : typeof deptOption?.memberCount === "number"
          ? deptOption.memberCount
          : null;

  const assignable = assignableDefaultRoles(roles);
  const options: TDefaultOption[] = [
    {
      id: NONE_VALUE,
      label: t("pz-people-and-roles:default_bar.none"),
      meaning: t("pz-people-and-roles:default_bar.none_about"),
    },
    ...assignable.map((role) => ({ id: role.id, label: role.name.label, meaning: role.meaning })),
  ];

  const activeValue = savingValue ?? defaultGrant?.role.id ?? NONE_VALUE;
  const selected = options.find(({ id }) => id === activeValue) ?? null;
  const currentLabel = selected?.label ?? defaultGrant?.role.name.label ?? t("pz-people-and-roles:default_bar.none");

  const change = async (nextValue: string) => {
    const currentValue = defaultGrant?.role.id ?? NONE_VALUE;
    if (nextValue === currentValue) return;
    setSavingValue(nextValue);
    setError(null);
    try {
      const done = await withReason(async (reason) => {
        if (nextValue === NONE_VALUE) {
          if (defaultGrant?.id) await grantsService.remove(defaultGrant.id, reason);
          return true;
        }
        if (defaultGrant?.id) {
          await grantsService.changeRole(defaultGrant.id, nextValue, reason);
          return true;
        }
        await grantsService.create(
          { department: departmentId },
          nextValue,
          { kind: "department", id: departmentId, label: departmentLabel },
          reason
        );
        return true;
      });
      if (done) await onChanged();
    } catch (refusal) {
      setError(
        refusalMessage(refusal as TPzError, t("pz-people-and-roles:role_not_changed"), t, (permissions) =>
          t("pz-people-and-roles:missing_permissions", { permissions })
        )
      );
    }
    setSavingValue(null);
  };

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-subtle bg-surface-2 px-3.5 py-3">
      <div className={cn("flex flex-col gap-2.5", !compact && "sm:flex-row sm:items-center sm:justify-between")}>
        <div className="flex min-w-0 items-start gap-2.5">
          <span
            aria-hidden="true"
            className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-layer-1 text-tertiary"
          >
            <HierarchyOutline className="size-3.5" />
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <span className="text-body-xs-medium text-primary">{t("pz-people-and-roles:default_bar.title")}</span>
              {memberCount !== null && (
                <span className="text-caption-md-regular text-tertiary">
                  {t("pz-people-and-roles:default_member_count", { count: memberCount })}
                </span>
              )}
            </div>
            <p className="text-caption-md-regular text-tertiary">{t("pz-people-and-roles:default_note")}</p>
          </div>
        </div>

        {canGive && (assignable.length > 0 || defaultGrant) ? (
          <div className={cn("flex shrink-0 items-center gap-1.5", !compact && "sm:w-64")}>
            <Select<TDefaultOption>
              getValues={() => options}
              value={selected}
              onChange={(value) => value && void change(value)}
              getOptionValue={({ id }) => id}
              getOptionLabel={({ label }) => label}
              getOptionDescription={({ meaning }) => meaning}
              placeholder={t("pz-people-and-roles:default_bar.aria", { place: departmentLabel })}
              showSearch={false}
              pinSelected={false}
              disabled={!!savingValue}
            >
              <Select.Trigger<TDefaultOption> variant="select-md" className="w-full">
                <span className="min-w-0 grow truncate text-start">
                  <bdi>{currentLabel}</bdi>
                </span>
              </Select.Trigger>
            </Select>
            {savingValue && (
              <span
                aria-hidden="true"
                className="border-t-accent-primary size-3.5 shrink-0 animate-spin rounded-full border-2 border-subtle"
              />
            )}
          </div>
        ) : (
          <span className="shrink-0 text-body-xs-medium text-primary">
            <bdi>{currentLabel}</bdi>
          </span>
        )}
      </div>

      {error && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {error}
        </p>
      )}
    </div>
  );
}
