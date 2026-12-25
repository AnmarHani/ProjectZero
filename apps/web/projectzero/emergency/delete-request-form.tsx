// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestService } from "@/projectzero/services/request.service";

/** An org admin asks for it by the number, and a manager of the department decides. */
export function DeleteRequestForm() {
  const { t } = useTranslation();
  const [typed, setTyped] = useState("");
  const [reason, setReason] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [answer, setAnswer] = useState<{ variant: "info" | "danger"; title: string }>();
  const number = typed.trim().toUpperCase();

  const ask = async (event: FormEvent) => {
    event.preventDefault();
    if (!number || !reason.trim()) return;
    setIsSending(true);
    try {
      await requestService.askToDelete(number, reason.trim());
      setTyped("");
      setReason("");
      setAnswer({ variant: "info", title: t("pz-emergency:delete.asked", { number }) });
    } catch (refusal) {
      const { code, message } = refusal as TPzError;
      const title = code === "not_found" ? t("pz-emergency:delete.unknown") : message || t("pz-common:try_again");
      setAnswer({ variant: "danger", title });
    }
    setIsSending(false);
  };

  return (
    <form className="flex max-w-xl flex-col items-start gap-4" onSubmit={(event) => void ask(event)}>
      <div className="w-72 max-w-full">
        <InputField
          size="md"
          orientation="vertical"
          label={t("pz-emergency:delete.number")}
          placeholder="IT-142"
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
        />
      </div>
      <div className="w-full">
        <TextAreaField
          size="lg"
          label={t("pz-emergency:dialog.reason")}
          required
          rows={3}
          maxLength={1000}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
      </div>
      <div role="status" className="w-full empty:hidden">
        {answer && <Banner placement="inline" {...answer} />}
      </div>
      <Button
        type="submit"
        variant="secondary"
        size="md"
        stretch="auto"
        label={t("pz-emergency:delete.ask")}
        loading={isSending}
        disabled={!number || !reason.trim()}
      />
    </form>
  );
}
