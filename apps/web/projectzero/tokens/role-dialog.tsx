// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { GrantRoleSelect } from "@/projectzero/access/people-and-roles/grant-role-select";
import { grantsService } from "@/projectzero/access/people-and-roles/grants.service";
import { placeOf } from "@/projectzero/access/people-and-roles/helpers";
import { PlaceSelect } from "@/projectzero/access/place-select";
import { useReason } from "@/projectzero/components/reason-dialog";
import { isolated } from "@/projectzero/i18n/label";
import type { TPlaceOption } from "@/projectzero/services/access.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TServiceAccountDetail } from "./types";
import { useRefusal } from "./use-refusal";
import { FormWindow } from "./window";

type Props = { account: TServiceAccountDetail; onGiven: () => void; onClose: () => void };

/** A role for a service account in one place: only those that the reader has the right to give to one. */
export function RoleDialog({ account, onGiven, onClose }: Props) {
  const { t } = useTranslation();
  const messageOf = useRefusal();
  const { withReason, reasonDialog } = useReason();
  const [place, setPlace] = useState<TPlaceOption | null>(null);
  const [roleId, setRoleId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();
  const { data: roles, error: closed } = useSWR(
    place ? ["pz-roles-for-accounts", place.kind, place.id] : null,
    ([, kind, id]) => grantsService.rolesForAccounts(placeOf({ kind, id })),
    { shouldRetryOnError: false }
  );
  const role = roles?.find(({ id }) => id === roleId);

  const give = async () => {
    if (!place || !role) return;
    setIsSaving(true);
    setError(undefined);
    try {
      const entry = { kind: "person" as const, id: account.id, label: account.name };
      const given = await withReason((reason) => grantsService.create(placeOf(place), role.id, entry, reason));
      if (given) return onGiven();
    } catch (refusal) {
      setError(messageOf(refusal));
    }
    setIsSaving(false);
  };

  return (
    <>
      <FormWindow
        title={t("pz-tokens:role.title", { name: isolated(account.name) })}
        about={t("pz-tokens:role.about")}
        save={t("pz-tokens:role.add")}
        isSaving={isSaving}
        isDisabled={!role}
        error={error}
        onSave={give}
        onClose={onClose}
      >
        <div className="flex flex-col gap-1.5">
          <span className="text-body-xs-medium text-primary">{t("pz-roles:place")}</span>
          <PlaceSelect
            value={place}
            onChange={(next) => {
              setPlace(next);
              setRoleId(null);
              setError(undefined);
            }}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <span className="text-body-xs-medium text-primary">{t("pz-tokens:role.role")}</span>
          <GrantRoleSelect
            roles={roles ?? []}
            value={roleId}
            onChange={setRoleId}
            variant="select-md"
            showDescriptions
            disabled={!roles}
          />
          <p role="status" className="text-caption-md-regular text-tertiary">
            {(closed as TPzError | undefined)?.message ||
              (roles?.length === 0 && t("pz-tokens:role.none")) ||
              role?.meaning ||
              (!place && t("pz-tokens:role.place_first"))}
          </p>
        </div>
      </FormWindow>
      {reasonDialog}
    </>
  );
}
