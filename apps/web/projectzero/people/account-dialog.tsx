// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { peopleService } from "@/projectzero/services/people.service";
import type { TMemberRow } from "@/projectzero/services/people.service";
import { nameOf } from "./people-table";

type Props = {
  person: TMemberRow;
  /** Close the account, or open it again. */
  action: "deactivate" | "reactivate";
  onChanged: () => Promise<unknown>;
  onClose: () => void;
};

/** Asks before an account is closed or opened again, and says what depends on the person. */
export function AccountDialog({ person, action, onChanged, onClose }: Props) {
  const { t } = useTranslation();
  const { id } = person.member;
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);
  const { data: totals, error: noTotals } = useSWR(
    action === "deactivate" ? ["pz-depends-on", id] : null,
    () => peopleService.dependsOn(id),
    // The server records each time somebody looks.
    { revalidateOnFocus: false, revalidateOnReconnect: false, revalidateIfStale: false, shouldRetryOnError: false }
  );

  const save = async () => {
    setIsSaving(true);
    setError(undefined);
    try {
      await peopleService[action](id);
      await onChanged();
      onClose();
    } catch (refusal) {
      setError((refusal as TPzError).message || t("pz-common:try_again"));
      setIsSaving(false);
    }
  };

  const depends = () => {
    if (noTotals) return t("pz-people:deactivate.unknown");
    if (!totals) return t("pz-people:deactivate.counting");
    const { open_requests: requests, pending_approvals: approvals } = totals;
    return t(`pz-people:deactivate.${requests + approvals > 0 ? "depends" : "nothing"}`, { requests, approvals });
  };

  return (
    <ConfirmDialog
      isOpen
      variant={action === "deactivate" ? "danger" : "primary"}
      title={t(`pz-people:${action}.title`, { name: nameOf(person.member) })}
      content={
        <span className="flex flex-col gap-2">
          <span>{t(`pz-people:${action}.text`)}</span>
          {action === "deactivate" && <span role="status">{depends()}</span>}
          {error && (
            <span role="alert" className="text-danger-primary">
              {error}
            </span>
          )}
        </span>
      }
      primaryButtonText={{ default: t(`pz-people:${action}.do`), loading: t(`pz-people:${action}.do`) }}
      isSubmitting={isSaving}
      isDisabled={action === "deactivate" && !totals && !noTotals}
      handleSubmit={save}
      handleClose={onClose}
    />
  );
}
