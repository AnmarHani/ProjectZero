// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { SettingsHeading } from "@/components/settings/heading";
import { grantsService } from "@/projectzero/access/people-and-roles/grants.service";
import { useReason } from "@/projectzero/components/reason-dialog";
import { isolated } from "@/projectzero/i18n/label";
import { RoleDialog } from "./role-dialog";
import type { TAccountAccess, TServiceAccountDetail } from "./types";
import { useRefusal } from "./use-refusal";

type Props = { account: TServiceAccountDetail; onChanged: () => void };

/** What a service account may do, and where. */
export function AccountRoles({ account, onChanged }: Props) {
  const { t } = useTranslation();
  const messageOf = useRefusal();
  const { withReason, reasonDialog } = useReason();
  const [isAdding, setIsAdding] = useState(false);
  const [removing, setRemoving] = useState<TAccountAccess>();
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();

  const nameOf = ({ kind, label }: TAccountAccess["place"]) =>
    kind === "organization" ? t("pz-roles:organization") : (label ?? t("pz-tokens:role.hidden"));

  const close = () => {
    setRemoving(undefined);
    setError(undefined);
  };
  const remove = async ({ id }: TAccountAccess) => {
    setIsSaving(true);
    setError(undefined);
    try {
      const isDone = await withReason((reason) => grantsService.remove(id, reason).then(() => true));
      if (isDone) onChanged();
      close();
    } catch (refusal) {
      setError(messageOf(refusal));
    }
    setIsSaving(false);
  };

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-tokens:role.roles")}
        description={t("pz-tokens:role.roles_about")}
        control={
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-tokens:role.add")}
            onClick={() => setIsAdding(true)}
          />
        }
      />
      {account.access.length > 0 ? (
        <ul
          aria-label={t("pz-tokens:role.roles")}
          className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle"
        >
          {account.access.map((given) => (
            <li key={given.id} className="flex items-center gap-3 px-4 py-3">
              <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                <p className="text-body-sm-medium break-words text-primary">
                  <bdi>{given.role.name.label}</bdi>
                </p>
                <p className="text-body-xs-regular break-words text-secondary [unicode-bidi:isolate]">
                  <bdi>{nameOf(given.place)}</bdi>{" "}
                  {given.place.kind !== "organization" && given.place.label && (
                    <span className="text-tertiary">({t(`pz-roles:kind.${given.place.kind}`)})</span>
                  )}
                </p>
                {given.by && (
                  <p className="text-caption-md-regular text-tertiary">
                    {t("pz-tokens:role.given", {
                      name: isolated(given.by.display_name),
                      date: renderFormattedDate(given.since) ?? "",
                    })}
                  </p>
                )}
              </div>
              {given.can_change && (
                <Button
                  variant="secondary"
                  size="sm"
                  stretch="auto"
                  label={t("remove")}
                  aria-label={t("pz-tokens:role.remove_one", {
                    role: given.role.name.label,
                    place: nameOf(given.place),
                  })}
                  onClick={() => setRemoving(given)}
                />
              )}
            </li>
          ))}
        </ul>
      ) : (
        <EmptyStateCompact
          assetKey="members"
          title={t("pz-tokens:role.empty")}
          description={t("pz-tokens:role.empty_about")}
        />
      )}
      {isAdding && (
        <RoleDialog
          account={account}
          onGiven={() => {
            setIsAdding(false);
            onChanged();
          }}
          onClose={() => setIsAdding(false)}
        />
      )}
      {removing && (
        <ConfirmDialog
          isOpen
          title={t("pz-tokens:role.remove_title", {
            role: isolated(removing.role.name.label),
            place: isolated(nameOf(removing.place)),
          })}
          content={
            <span className="flex flex-col gap-2">
              <span>{t("pz-tokens:role.remove_about")}</span>
              {error && (
                <span role="alert" className="text-danger-primary">
                  {error}
                </span>
              )}
            </span>
          }
          primaryButtonText={{ default: t("remove"), loading: t("remove") }}
          isSubmitting={isSaving}
          handleSubmit={() => remove(removing)}
          handleClose={close}
        />
      )}
      {reasonDialog}
    </section>
  );
}
