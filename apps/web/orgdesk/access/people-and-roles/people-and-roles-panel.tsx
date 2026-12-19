// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { LockOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { AccessExplainer } from "@/orgdesk/access/access-explainer";
import { useReason } from "@/orgdesk/components/reason-dialog";
import type { TGrantRow } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { AddGrantRow } from "./add-grant-row";
import { DefaultRoleBar } from "./default-role-bar";
import { GrantRow } from "./grant-row";
import { grantsService } from "./grants.service";
import {
  audienceNames,
  groupGrantRows,
  holdsRequestTypes,
  leadKeyOf,
  parentPlaceOf,
  placeOf,
  refusalMessage,
  splitDefaultGrant,
} from "./helpers";
import type { TPlaceTarget } from "./helpers";
import { usePlaceGrants } from "./use-place-grants";

type Props = {
  target: TPlaceTarget;
  /** Compact stacked rows for narrow containers like a drawer. */
  compact?: boolean;
  /** Navigate/switch to a parent place when the user clicks "From ...". */
  onOpenPlace?: (target: TPlaceTarget) => void;
  /** Switch to the Approval tab when already inside the request type builder. */
  onOpenApprovalSteps?: () => void;
  /** Called after any grant is created, changed, or removed. */
  onChanged?: () => Promise<unknown> | void;
  /** Hide the footer privacy note when rendered inside a section that supplies its own footer. */
  hideFooter?: boolean;
};

/**
 * Shared body for "People and roles" of any place: lead line, add row, role meaning, entity-grouped grant rows with
 * role chips, request privacy note, audit note, and read-only states.
 */
export function PeopleAndRolesPanel({
  target,
  compact,
  onOpenPlace,
  onOpenApprovalSteps,
  onChanged,
  hideFooter,
}: Props) {
  const { t } = useTranslation();
  const { withReason, reasonDialog } = useReason();
  const { data, error, isLoading, reload, retry } = usePlaceGrants(target, onChanged);

  const [removing, setRemoving] = useState<TGrantRow | null>(null);
  const [isRemoving, setIsRemoving] = useState(false);
  const [rowErrors, setRowErrors] = useState<Record<string, string>>({});
  const [explaining, setExplaining] = useState<{ id: string; name: string } | null>(null);

  const placeKind = data?.place.kind ?? target.kind;
  const placeLabel = data?.place.label ?? target.label ?? t(`od-roles:kind.${placeKind}`);
  const parent = data ? parentPlaceOf(data.place.above) : null;
  const canGive = !!data?.can.includes("give");
  const isContainerPrivacy = placeKind === "department" || placeKind === "folder";
  const leadText = t(`od-people-and-roles:lead.${leadKeyOf(target, parent)}`, {
    place: placeLabel,
    parent: parent?.label ?? "",
  });

  const confirmRemove = async () => {
    if (!removing?.id) return;
    const grantId = removing.id;
    setIsRemoving(true);
    setRowErrors((prev) => {
      if (!(grantId in prev)) return prev;
      const next = { ...prev };
      delete next[grantId];
      return next;
    });
    try {
      const done = await withReason((reason) => grantsService.remove(grantId, reason).then(() => true));
      if (done) await reload();
    } catch (refusal) {
      const message = refusalMessage(refusal as TOdError, t("od-people-and-roles:not_removed"), t, (permissions) =>
        t("od-people-and-roles:missing_permissions", { permissions })
      );
      setRowErrors((prev) => ({ ...prev, [grantId]: message }));
    }
    setIsRemoving(false);
    setRemoving(null);
  };

  if (isLoading && !data) {
    return (
      <div className="flex flex-col gap-4" aria-busy="true">
        <Loader className="flex flex-col gap-2">
          <Loader.Item height="16px" width="70%" />
          <Loader.Item height="40px" width="100%" />
          <Loader.Item height="48px" width="100%" />
          <Loader.Item height="48px" width="100%" />
          <Loader.Item height="48px" width="100%" />
        </Loader>
      </div>
    );
  }

  if (!data && error) {
    const odError = error as TOdError;
    if (odError.code === "forbidden") {
      return (
        <div className="flex flex-col gap-3 rounded-lg border border-subtle bg-surface-2 px-4 py-4">
          <p className="text-body-xs-regular text-secondary">{t(`od-people-and-roles:read_only.${placeKind}`)}</p>
        </div>
      );
    }
    if (odError.code === "not_found") {
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("od-people-and-roles:not_found")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    }
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("od-people-and-roles:could_not_load")}
        description={odError.message || undefined}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: retry, variant: "secondary" }]}
      />
    );
  }

  if (!data) return null;

  const isDepartment = placeKind === "department";
  const departmentId = isDepartment ? (data.place.id ?? target.id ?? null) : null;
  const { defaultGrant, rest } = isDepartment
    ? splitDefaultGrant(data.results)
    : { defaultGrant: null, rest: data.results };
  const groups = groupGrantRows(rest);

  return (
    <div className="flex flex-col gap-4">
      <p className="text-body-xs-regular text-secondary">{leadText}</p>

      {departmentId && (
        <DefaultRoleBar
          departmentId={departmentId}
          departmentLabel={placeLabel}
          defaultGrant={defaultGrant}
          roles={data.roles}
          canGive={canGive}
          compact={compact}
          withReason={withReason}
          onChanged={reload}
        />
      )}

      {canGive ? (
        <AddGrantRow
          target={target}
          placeKind={placeKind}
          roles={data.roles}
          compact={compact}
          withReason={withReason}
          onAdded={reload}
        />
      ) : (
        <div className="rounded-lg border border-subtle bg-surface-2 px-3 py-2.5 text-body-xs-regular text-secondary">
          {t(`od-people-and-roles:read_only.${placeKind}`)}
        </div>
      )}

      {groups.length === 0 ? (
        <EmptyStateCompact
          assetKey="members"
          title={t("od-people-and-roles:empty")}
          rootClassName="rounded-lg border border-subtle py-8"
        />
      ) : (
        <div className="overflow-hidden rounded-lg border border-subtle">
          {!compact && (
            <div
              aria-hidden="true"
              className="hidden border-b border-subtle bg-surface-2 px-3 py-2 text-caption-md-medium text-tertiary sm:grid sm:grid-cols-[minmax(0,1.15fr)_minmax(0,2fr)_2.25rem] sm:gap-3"
            >
              <span>{t("od-people-and-roles:columns.who")}</span>
              <span>{t("od-people-and-roles:columns.roles")}</span>
              <span />
            </div>
          )}
          <div
            role="list"
            aria-label={t("od-people-and-roles:title", { place: placeLabel })}
            className="divide-y divide-subtle"
          >
            {groups.map((group) => (
              <GrantRow
                key={group.key}
                group={group}
                placeKind={placeKind}
                roles={data.roles}
                canGive={canGive}
                compact={compact}
                externalErrors={rowErrors}
                withReason={withReason}
                onChanged={reload}
                onRequestRemove={setRemoving}
                onExplain={setExplaining}
                onOpenPlace={onOpenPlace}
                onOpenApprovalSteps={onOpenApprovalSteps}
                approvalStepsHref={target.approvalStepsHref}
              />
            ))}
          </div>
        </div>
      )}

      {!hideFooter && (
        <div className="flex flex-col gap-2 pt-1">
          {holdsRequestTypes(placeKind) && (
            <div className={cn("flex items-start gap-2 text-body-xs-regular text-secondary")}>
              <LockOutline className="mt-0.5 size-3.5 shrink-0 text-tertiary" aria-hidden="true" />
              <p className="min-w-0">
                {isContainerPrivacy
                  ? t("od-people-and-roles:foot.privacy_container", { place: placeLabel })
                  : t("od-people-and-roles:foot.privacy_type")}{" "}
                {placeKind === "type" && onOpenApprovalSteps && (
                  <button
                    type="button"
                    onClick={onOpenApprovalSteps}
                    className="cursor-pointer rounded-xs text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
                  >
                    {t("od-people-and-roles:foot.open_steps")}
                  </button>
                )}
                {placeKind === "type" && !onOpenApprovalSteps && target.approvalStepsHref && (
                  <Link
                    href={target.approvalStepsHref}
                    className="rounded-xs text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
                  >
                    {t("od-people-and-roles:foot.open_steps")}
                  </Link>
                )}
              </p>
            </div>
          )}
          <p className="text-caption-md-regular text-tertiary">{t("od-people-and-roles:foot.recorded")}</p>
        </div>
      )}

      <ConfirmDialog
        isOpen={!!removing}
        isSubmitting={isRemoving}
        title={t("od-people-and-roles:remove_title")}
        content={
          removing &&
          t("od-people-and-roles:remove_text", {
            name: audienceNames(removing),
            role: removing.role.name.label,
          })
        }
        primaryButtonText={{
          default: t("od-people-and-roles:remove_button"),
          loading: t("od-people-and-roles:remove_button"),
        }}
        handleClose={() => setRemoving(null)}
        handleSubmit={confirmRemove}
      />
      {explaining && (
        <AccessExplainer person={explaining} place={placeOf(target)} onClose={() => setExplaining(null)} />
      )}
      {reasonDialog}
    </div>
  );
}
