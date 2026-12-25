// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { isolated } from "@/projectzero/i18n/label";
import type { TGoesOn, TToken } from "./types";
import { useRefusal } from "./use-refusal";
import { ListWindow } from "./window";

type Props = {
  token: TToken;
  /** Answers with what goes on, if the server tells the reader. */
  revoke: () => Promise<TGoesOn[] | void>;
  onRevoked: () => void;
  onClose: () => void;
};

const KINDS = new Set(["rule", "template_schedule", "grant", "role", "team", "department"]);

/** Stops a token for good, and then names what it has set up that goes on. */
export function RevokeDialog({ token, revoke, onRevoked, onClose }: Props) {
  const { t } = useTranslation();
  const messageOf = useRefusal();
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();
  const [goesOn, setGoesOn] = useState<TGoesOn[]>();
  const name = isolated(token.name);

  const save = async () => {
    setIsSaving(true);
    setError(undefined);
    try {
      const left = await revoke();
      onRevoked();
      if (left?.length) return setGoesOn(left);
      setToast({ type: "success", title: t("pz-tokens:revoke.done", { name }) });
      onClose();
    } catch (refusal) {
      setError(messageOf(refusal));
      setIsSaving(false);
    }
  };

  if (goesOn)
    return (
      <ListWindow
        title={t("pz-tokens:revoke.done", { name })}
        about={t("pz-tokens:revoke.goes_on")}
        rows={goesOn.map(({ kind, name: what }) => ({
          name: what,
          kind: KINDS.has(kind) ? t(`pz-tokens:revoke.kind.${kind}`) : undefined,
        }))}
        onClose={onClose}
      />
    );

  return (
    <ConfirmDialog
      isOpen
      title={t("pz-tokens:revoke.title", { name })}
      content={
        <span className="flex flex-col gap-2">
          <span>{t("pz-tokens:revoke.about")}</span>
          <span>{t("pz-tokens:revoke.about_left")}</span>
          {error && (
            <span role="alert" className="text-danger-primary">
              {error}
            </span>
          )}
        </span>
      }
      primaryButtonText={{ default: t("pz-tokens:revoke.do"), loading: t("pz-tokens:revoke.do") }}
      isSubmitting={isSaving}
      handleSubmit={save}
      handleClose={onClose}
    />
  );
}
