// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useRef, useState } from "react";
import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { useReason } from "@/projectzero/components/reason-dialog";
import { ProjectZeroPersonPicker } from "@/projectzero/people/manager-select";
import { tokensService } from "@/projectzero/services/tokens.service";
import type { TPersonRef } from "@/projectzero/services/people.service";
import type { TServiceAccountDetail } from "./types";
import { useRefusal } from "./use-refusal";
import { FormWindow } from "./window";

const PICTURES = "image/png,image/jpeg,image/webp";

type Props = {
  /** The one that changes. Without it, a new one is made. */
  account?: TServiceAccountDetail;
  onSaved: (account: TServiceAccountDetail) => void;
  onClose: () => void;
};

/** A new service account, or its name, picture, purpose and responsible person. */
export const AccountDialog = observer(function AccountDialog({ account, onSaved, onClose }: Props) {
  const { t } = useTranslation();
  const messageOf = useRefusal();
  const { data: currentUser } = useUser();
  const pictureId = useId();
  const file = useRef<HTMLInputElement>(null);
  const [name, setName] = useState(account?.name ?? "");
  const [purpose, setPurpose] = useState(account?.purpose ?? "");
  const [responsible, setResponsible] = useState<TPersonRef | null>(() => {
    if (account) return account.responsible?.is_active ? account.responsible : null;
    return currentUser ? { id: currentUser.id, display_name: currentUser.display_name } : null;
  });
  const { withReason, reasonDialog } = useReason(
    responsible?.id === currentUser?.id ? undefined : responsible?.display_name
  );
  /** A new one, null to take the present one away, or undefined to leave it. */
  const [picture, setPicture] = useState<File | null>();
  const [wasTried, setWasTried] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();
  const present = picture === undefined ? account?.picture : undefined;
  const problems = {
    name: !name.trim() && t("pz-tokens:account.name_needed"),
    purpose: !purpose.trim() && t("pz-tokens:account.purpose_needed"),
    responsible: !responsible && t("pz-tokens:account.responsible_needed"),
  };
  const problemOf = (field: keyof typeof problems) => (wasTried && problems[field]) || undefined;

  const save = async () => {
    setWasTried(true);
    setError(undefined);
    if (!responsible || problems.name || problems.purpose) return;
    const values = { name: name.trim(), purpose: purpose.trim(), responsible: responsible.id };
    setIsSaving(true);
    try {
      let saved = account
        ? await withReason((reason) => tokensService.changeAccount(account.id, values, reason))
        : await tokensService.makeAccount(values);
      if (!saved) return setIsSaving(false);
      if (picture !== undefined) {
        try {
          saved = await tokensService.setPicture(saved.id, picture);
        } catch (refusal) {
          if (account) throw refusal;
          // The account is there. Trying again here would make a second one.
          setToast({
            type: "error",
            title: t("pz-tokens:account.no_picture"),
            message: messageOf(refusal),
          });
        }
      }
      onSaved(saved);
    } catch (refusal) {
      setError(messageOf(refusal));
      setIsSaving(false);
    }
  };

  return (
    <>
      <FormWindow
        title={account ? t("pz-tokens:account.change") : t("pz-tokens:account.new")}
        about={account ? undefined : t("pz-tokens:account.new_about")}
        save={account ? t("save") : t("pz-tokens:account.make")}
        isSaving={isSaving}
        error={error}
        onSave={save}
        onClose={onClose}
      >
        <InputField
          size="lg"
          orientation="vertical"
          dir="auto"
          label={t("name")}
          hint={t("pz-tokens:account.name_hint")}
          maxLength={100}
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={problemOf("name")}
          // The window opens to be typed in.
          // oxlint-disable-next-line jsx-a11y/no-autofocus
          autoFocus
        />
        <TextAreaField
          size="lg"
          rows={3}
          dir="auto"
          label={t("pz-tokens:account.purpose")}
          hint={t("pz-tokens:account.purpose_hint")}
          maxLength={500}
          value={purpose}
          onChange={(event) => setPurpose(event.target.value)}
          error={problemOf("purpose")}
        />
        <ProjectZeroPersonPicker
          label={t("pz-tokens:account.responsible")}
          hint={t("pz-tokens:account.responsible_hint")}
          value={responsible}
          onChange={setResponsible}
          error={problemOf("responsible")}
        />
        <div role="group" aria-labelledby={pictureId} className="flex flex-col gap-2">
          <span id={pictureId} className="text-body-xs-medium text-primary">
            {t("pz-tokens:account.picture")}
          </span>
          <div className="flex flex-wrap items-center gap-3">
            {picture ? (
              <span className="min-w-0 text-body-xs-regular break-all text-secondary">{picture.name}</span>
            ) : (
              <Avatar size="xl" src={getFileURL(present ?? "")} fallback={name.trim()[0]?.toUpperCase()} />
            )}
            <input
              ref={file}
              type="file"
              accept={PICTURES}
              className="hidden"
              aria-label={t("pz-tokens:account.picture")}
              onChange={(event) => {
                setPicture(event.target.files?.[0] ?? undefined);
                event.target.value = "";
              }}
            />
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t(present || picture ? "pz-tokens:account.picture_change" : "pz-tokens:account.picture_choose")}
              onClick={() => file.current?.click()}
            />
            {(present || picture) && (
              <Button
                variant="ghost"
                size="md"
                stretch="auto"
                label={t("pz-tokens:account.picture_remove")}
                onClick={() => setPicture(account?.picture ? null : undefined)}
              />
            )}
          </div>
          <p className="text-caption-md-regular text-tertiary">{t("pz-tokens:account.picture_hint")}</p>
        </div>
      </FormWindow>
      {reasonDialog}
    </>
  );
});
