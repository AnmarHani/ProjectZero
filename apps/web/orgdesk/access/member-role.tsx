// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { useReason } from "@/orgdesk/components/reason-dialog";
import { accessService } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { OrgdeskRoleSelect } from "./role-select";
import { useProjectAccess } from "./use-project-access";

type Props = { workspaceSlug: string; projectId: string; userId: string };

/** The role column of a project's members. A role that comes from a group is named with the group. */
export const OrgdeskMemberRole = observer(function OrgdeskMemberRole({ workspaceSlug, projectId, userId }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const { decides, rowOf, reload } = useProjectAccess(workspaceSlug, projectId);
  const { withReason, reasonDialog } = useReason();
  const [saving, setSaving] = useState<string | null>(null);

  const row = rowOf(userId);
  if (!row) return null;
  const { roles, via } = row.od;
  const own = via.find(({ kind }) => kind === "person");
  const through = roles.flatMap(({ id, name }) => {
    const names = via.filter(({ kind, role }) => kind !== "person" && role === id).map(({ label }) => label);
    return names.length > 0 ? [{ id, role: name.label, names: new Intl.ListFormat(currentLocale).format(names) }] : [];
  });
  const shown = own ? roles.filter(({ id }) => id === own.role) : roles;

  const change = async (role: string) => {
    setSaving(role);
    try {
      await withReason((reason) => accessService.changeProjectRole(workspaceSlug, projectId, row.id, role, reason));
      await reload();
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-access:project.role_not_changed"),
        message: message || t("od-common:try_again"),
      });
    }
    setSaving(null);
  };

  return (
    <div className="flex w-40 flex-col whitespace-normal">
      {decides && own && userId !== currentUser?.id ? (
        <div className="-ms-2">
          <OrgdeskRoleSelect
            placeType="project"
            variant="select-ghost-md"
            value={saving ?? own.role}
            onChange={(role) => void change(role)}
            disabled={!!saving}
          />
        </div>
      ) : (
        <span>{new Intl.ListFormat(currentLocale).format(shown.map(({ name }) => name.label))}</span>
      )}
      {through.map(({ id, role, names }) => (
        <span key={id} className="text-caption-md-regular text-tertiary">
          {t(`od-access:project.${!own ? "through" : own.role === id ? "same_through" : "also_through"}`, {
            role,
            names,
          })}
        </span>
      ))}
      {reasonDialog}
    </div>
  );
});
