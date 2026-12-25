// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useParams } from "next/navigation";
import useSWR, { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { useFilter } from "@makeplane/propel/components/combobox";
import { ComboboxField } from "@makeplane/propel/components/combobox-field";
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
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { isolated } from "@/projectzero/i18n/label";
import type { TMe } from "@/projectzero/services/me.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useAccess, useReloadAccess } from "@/projectzero/store/use-access";
import { GRANTS_KEY } from "../people-and-roles/use-place-grants";
import { ownershipService } from "./ownership.service";
import { MANAGE_ADMINS, candidates, personLabel, transferBody } from "./rules";
import type { TCandidate } from "./rules";

export function TransferOwnership() {
  const { t } = useTranslation();
  const { me, can } = useAccess();
  const [open, setOpen] = useState(false);
  if (!me || !can(MANAGE_ADMINS)) return null;
  return (
    <>
      <Button
        variant="secondary"
        size="md"
        stretch="auto"
        label={t("pz-owner:transfer")}
        onClick={() => setOpen(true)}
      />
      {open && <TransferDialog key={me.id} userId={me.id} onClose={() => setOpen(false)} />}
    </>
  );
}

function TransferDialog({ userId, onClose }: { userId: string; onClose: () => void }) {
  const { t } = useTranslation();
  const { contains } = useFilter();
  const { workspaceSlug } = useParams();
  const { mutate } = useSWRConfig();
  const reloadAccess = useReloadAccess();
  const noteId = useId();
  const {
    data,
    error,
    mutate: reloadPeople,
  } = useSWR(["pz-owner-candidates", userId, workspaceSlug], () => ownershipService.active(workspaceSlug.toString()));
  const [chosen, setChosen] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const options = useMemo(() => candidates(error ? [] : (data ?? []), userId), [data, error, userId]);
  const person = options.find((candidate) => candidate.id === chosen);
  const body = transferBody(person, confirmed, reason);

  function revalidate() {
    void reloadAccess();
    void mutate((key) => Array.isArray(key) && [GRANTS_KEY, "pz-people", "pz-owner-candidates"].includes(key[0]));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    event.stopPropagation();
    if (!person || !body || sending.current) return;
    sending.current = true;
    setBusy(true);
    setFailure("");
    try {
      await ownershipService.transfer(body);
    } catch (problem) {
      const { code, message } = problem as TPzError;
      setConfirmed(null);
      setFailure(message || t(code === "network" ? "pz-owner:uncertain" : "pz-common:try_again"));
      revalidate();
      sending.current = false;
      setBusy(false);
      return;
    }
    // A successful transfer is final even if refreshing the rest of the page fails.
    onClose();
    setToast({ type: "success", title: t("pz-owner:sent", { person: isolated(person.name || person.email) }) });
    await mutate<TMe>(
      ["pz-me", userId],
      (me) =>
        me && {
          ...me,
          permissions: {
            ...me.permissions,
            organization: me.permissions.organization.filter((key) => key !== MANAGE_ADMINS),
          },
        },
      { revalidate: false }
    );
    revalidate();
  }

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="md">
        <form className="contents" onSubmit={(event) => void submit(event)} noValidate>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-owner:transfer")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex min-w-0 flex-col gap-4 pb-2 text-body-sm-regular text-secondary">
                <p>{t("pz-owner:impact")}</p>
                {error ? (
                  <div className="flex flex-wrap items-center gap-2">
                    <p role="alert" className="text-danger-primary">
                      {t("pz-owner:failed")}
                    </p>
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      stretch="auto"
                      label={t("common.retry")}
                      onClick={() => void reloadPeople()}
                    />
                  </div>
                ) : !data ? (
                  <p role="status">{t("pz-owner:loading")}</p>
                ) : !options.length ? (
                  <p role="status">{t("pz-owner:empty")}</p>
                ) : (
                  <>
                    <ComboboxField<string, TCandidate>
                      size="lg"
                      required
                      label={t("pz-owner:new_owner")}
                      aria-label={t("pz-owner:new_owner")}
                      placeholder={t("pz-owner:choose")}
                      value={person?.id ?? null}
                      items={options}
                      disabled={busy}
                      onValueChange={(id) => {
                        setChosen(id);
                        setConfirmed(null);
                        setFailure("");
                      }}
                      getItemValue={(candidate) => candidate.id}
                      getItemLabel={personLabel}
                      filter={(candidate, query) => contains(personLabel(candidate), query)}
                      empty={t("common.search.no_matches_found")}
                      searchLabel={t("common.search.label")}
                    />
                    <TextAreaField
                      size="lg"
                      rows={2}
                      id={noteId}
                      label={t("pz-owner:reason")}
                      maxLength={500}
                      dir={reason ? "auto" : undefined}
                      value={reason}
                      disabled={busy}
                      onChange={(event) => setReason(event.target.value)}
                    />
                    {person && (
                      <div className="min-w-0 break-words">
                        <CheckboxField
                          size="lg"
                          disabled={busy}
                          checked={confirmed === person.id}
                          label={t("pz-owner:confirm", { person: isolated(personLabel(person)) })}
                          onCheckedChange={(checked) => setConfirmed(checked ? person.id : null)}
                        />
                      </div>
                    )}
                    {failure && (
                      <p role="alert" className="text-danger-primary">
                        {failure}
                      </p>
                    )}
                  </>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              type="button"
              variant="secondary"
              size="md"
              stretch="auto"
              disabled={busy}
              label={t("cancel")}
              onClick={onClose}
            />
            <Button
              type="submit"
              variant="danger"
              size="md"
              stretch="auto"
              loading={busy}
              disabled={!body || busy}
              label={t("pz-owner:transfer")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
