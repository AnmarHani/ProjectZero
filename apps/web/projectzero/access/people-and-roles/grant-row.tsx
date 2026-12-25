// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Badge } from "@makeplane/propel/components/badge";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  CloseOutline,
  GlobeOutline,
  HierarchyOutline,
  InfoOutline,
  MembersOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn, getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { useUser } from "@/hooks/store/user";
import type { TGrantEntry, TGrantRow } from "@/projectzero/services/access.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { OwnerBadge } from "../owner/organization-roles";
import { mayAssign } from "../owner/rules";
import { grantsService } from "./grants.service";
import type { TGrantRole } from "./grants.service";
import { GrantRoleSelect } from "./grant-role-select";
import { audienceNames, refusalMessage, rowKey, singlePersonOf } from "./helpers";
import type { TGroupedGrant, TPlaceTarget } from "./helpers";
import { SourceChip } from "./source-chip";

type Props = {
  group: TGroupedGrant;
  supportsRequests: boolean;
  roles: TGrantRole[];
  canGive: boolean;
  compact?: boolean;
  externalErrors: Record<string, string>;
  withReason: <T>(call: (reason?: string) => Promise<T>) => Promise<T | null>;
  onChanged: () => Promise<unknown>;
  onRequestRemove: (row: TGrantRow) => void;
  onExplain?: (person: { id: string; name: string }) => void;
  onOpenPlace?: (target: TPlaceTarget) => void;
  onOpenApprovalSteps?: () => void;
  approvalStepsHref?: string;
};

const EntryAvatar = observer(function EntryAvatar({ entry }: { entry: TGrantEntry }) {
  const { getUserDetails } = useMember();
  if (entry.kind === "person") {
    return <Avatar size="sm" src={getFileURL(getUserDetails(entry.id ?? "")?.avatar_url ?? "")} alt={entry.label} />;
  }
  const Glyph =
    entry.kind === "everyone"
      ? GlobeOutline
      : entry.kind === "team"
        ? MembersOutline
        : entry.kind === "department"
          ? HierarchyOutline
          : UserOutline;
  return (
    <span
      aria-hidden="true"
      className="flex size-6 shrink-0 items-center justify-center rounded-full bg-layer-2 text-tertiary"
    >
      <Glyph className="size-3.5" />
    </span>
  );
});

/** One row per person, team, department, or audience, showing all of their roles as chips. */
export const GrantRow = observer(function GrantRow({
  group,
  supportsRequests,
  roles,
  canGive,
  compact,
  externalErrors,
  withReason,
  onChanged,
  onRequestRemove,
  onExplain,
  onOpenPlace,
  onOpenApprovalSteps,
  approvalStepsHref,
}: Props) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const [saving, setSaving] = useState<{ grantId: string; roleId: string } | null>(null);
  const [localErrors, setLocalErrors] = useState<Record<string, string>>({});

  const singlePerson = singlePersonOf(group);
  const names = audienceNames(group);
  const options = roles.filter(({ key }) => mayAssign(key, !!singlePerson));
  const manageAdmins = options.some(({ key }) => key === "admin");
  const hasReaderPrivacyNote =
    supportsRequests &&
    group.grants.some((grant) => !grant.opens_requests && grant.role.key === "reader" && grant.source.kind === "above");
  const allClosed = supportsRequests && group.grants.every((grant) => !grant.opens_requests);

  const changeRole = async (grant: TGrantRow, nextRoleId: string) => {
    if (!grant.id || nextRoleId === grant.role.id) return;
    const grantId = grant.id;
    setSaving({ grantId, roleId: nextRoleId });
    setLocalErrors((prev) => {
      if (!(grantId in prev)) return prev;
      const next = { ...prev };
      delete next[grantId];
      return next;
    });
    try {
      const updated = await withReason((reason) => grantsService.changeRole(grantId, nextRoleId, reason));
      if (updated) await onChanged();
    } catch (refusal) {
      const message = refusalMessage(refusal as TPzError, t("pz-people-and-roles:role_not_changed"), t, (permissions) =>
        t("pz-people-and-roles:missing_permissions", { permissions })
      );
      setLocalErrors((prev) => ({ ...prev, [grantId]: message }));
    }
    setSaving(null);
  };

  const subtitleOf = (entry: TGrantEntry): string | null => {
    if (entry.kind === "relation") return t("pz-people-and-roles:relation_note");
    if (entry.kind === "person" && entry.id === currentUser?.id) return t("pz-people-and-roles:you");
    if (entry.service_account) return t("pz-tokens:account.one");
    const parts: string[] = [];
    if ((entry.kind === "team" || entry.kind === "department") && typeof entry.detail === "number") {
      const countKey = group.hasDefault ? "default_member_count" : "member_count";
      parts.push(t(`pz-people-and-roles:${countKey}`, { count: entry.detail }));
    }
    if (group.hasDefault) {
      parts.push(t("pz-people-and-roles:default_note"));
    }
    return parts.length > 0 ? parts.join(" · ") : null;
  };

  const rowErrors = group.grants
    .map((grant) => (grant.id ? (localErrors[grant.id] ?? externalErrors[grant.id]) : undefined))
    .filter((message): message is string => !!message);

  const who = (
    <div className="flex min-w-0 flex-col gap-1.5">
      {group.audience.map((entry) => {
        const subtitle = subtitleOf(entry);
        return (
          <div key={`${entry.kind}:${entry.id ?? entry.label}`} className="flex min-w-0 items-center gap-2.5">
            <EntryAvatar entry={entry} />
            <div className="min-w-0 flex-1">
              <p
                className={cn("min-w-0 text-body-xs-medium break-words", allClosed ? "text-secondary" : "text-primary")}
              >
                <bdi>{entry.label}</bdi>
              </p>
              {subtitle && <p className="text-caption-md-regular text-tertiary">{subtitle}</p>}
            </div>
          </div>
        );
      })}
      {hasReaderPrivacyNote && (
        <p className="ps-8 text-caption-md-regular text-tertiary">{t("pz-people-and-roles:opens_no_requests_note")}</p>
      )}
    </div>
  );

  const roleChips = (
    <div className="flex min-w-0 flex-wrap items-center gap-2">
      {group.grants.map((grant) => {
        const opensNoRequests = !grant.opens_requests && supportsRequests;
        const canEdit = canGive && grant.can_change && grant.id !== null && mayAssign(grant.role.key, manageAdmins);
        const mayChangeRole = canEdit && options.length > 0;
        const isSavingThis = !!grant.id && saving?.grantId === grant.id;
        const sourceChip = (
          <SourceChip
            inline
            source={grant.source}
            onOpenPlace={onOpenPlace}
            onOpenApprovalSteps={onOpenApprovalSteps}
            approvalStepsHref={approvalStepsHref}
          />
        );

        if (canEdit) {
          return (
            <div
              key={rowKey(grant)}
              className="inline-flex max-w-full flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-subtle bg-surface-2 px-1.5 py-1"
            >
              {mayChangeRole ? (
                <div className="flex items-center gap-1">
                  <GrantRoleSelect
                    roles={options}
                    value={isSavingThis ? saving.roleId : grant.role.id}
                    currentRole={grant.role}
                    variant="select-md"
                    triggerClassName="w-auto min-w-24"
                    placeholder={t("pz-people-and-roles:change_role", { name: names })}
                    disabled={isSavingThis}
                    onChange={(roleId) => void changeRole(grant, roleId)}
                  />
                  {isSavingThis && (
                    <span
                      aria-hidden="true"
                      className="border-t-accent-primary size-3.5 shrink-0 animate-spin rounded-full border-2 border-subtle"
                    />
                  )}
                </div>
              ) : (
                <span className={cn("px-1 text-body-xs-medium", opensNoRequests ? "text-tertiary" : "text-primary")}>
                  <bdi>{grant.role.name.label}</bdi>
                </span>
              )}
              {sourceChip}
              {opensNoRequests && (
                <Badge size="sm" variant="neutral" label={t("pz-people-and-roles:opens_no_requests")} />
              )}
              <IconButton
                variant="ghost"
                size="xs"
                aria-label={t("pz-people-and-roles:remove_role", {
                  role: grant.role.name.label,
                  name: names,
                })}
                icon={<Icon icon={CloseOutline} />}
                onClick={() => onRequestRemove(grant)}
              />
            </div>
          );
        }

        return (
          <div
            key={rowKey(grant)}
            className="inline-flex max-w-full flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-subtle bg-layer-transparent px-2.5 py-1.5"
          >
            <span className={cn("text-body-xs-medium", opensNoRequests ? "text-tertiary" : "text-primary")}>
              {grant.role.key === "owner" ? <OwnerBadge /> : <bdi>{grant.role.name.label}</bdi>}
            </span>
            {sourceChip}
            {opensNoRequests && (
              <Badge size="sm" variant="neutral" label={t("pz-people-and-roles:opens_no_requests")} />
            )}
          </div>
        );
      })}
    </div>
  );

  const actions =
    canGive && singlePerson && onExplain ? (
      <div className="flex shrink-0 items-center justify-end">
        <IconButton
          variant="ghost"
          size="xs"
          aria-label={t("pz-access:why.ask")}
          icon={<Icon icon={InfoOutline} />}
          onClick={() => onExplain({ id: singlePerson.id, name: singlePerson.label })}
        />
      </div>
    ) : null;

  return (
    <div
      role="listitem"
      className={cn(
        "flex flex-col gap-2 px-3 py-2.5",
        allClosed && "bg-surface-2/40",
        !compact && "sm:grid sm:grid-cols-[minmax(0,1.15fr)_minmax(0,2fr)_2.25rem] sm:items-start sm:gap-3"
      )}
    >
      {compact ? (
        <>
          <div className="flex items-start gap-2">
            <div className="min-w-0 flex-1">{who}</div>
            {actions}
          </div>
          <div className="ps-8">{roleChips}</div>
        </>
      ) : (
        <>
          <div className="flex items-start gap-2 sm:contents">
            <div className="min-w-0 flex-1 sm:pt-1">{who}</div>
            <div className="sm:hidden">{actions}</div>
          </div>
          <div className="min-w-0 ps-8 sm:ps-0">{roleChips}</div>
          <div className="hidden sm:block sm:pt-1">{actions}</div>
        </>
      )}
      {rowErrors.map((message) => (
        <p
          key={message}
          role="alert"
          className={cn("text-body-xs-regular text-danger-primary", !compact && "sm:col-span-3")}
        >
          {message}
        </p>
      ))}
    </div>
  );
});
