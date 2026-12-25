// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";

/** What the person would gain. The label is null when they may not know the name. */
type TGrowth = {
  kind:
    | "permissions"
    | "team"
    | "department"
    | "manages"
    | "stand_ins"
    | "resolves"
    | "views"
    | "approves"
    | "looks_after"
    | "form_answers";
  place?: Record<string, unknown>;
  label: string | null;
};
type TQuestion = { refusal: TPzError; answer: (reason: string | null) => void };

/**
 * For every call that can give the person who makes it more access. The server then refuses it with
 * `reason_required`; this asks for the reason and sends the same call again.
 *
 *     const { withReason, reasonDialog } = useReason();
 *     await withReason((reason) => service.change(id, { ...values, reason }));
 *
 * The answer is null when the person closes the window, and nothing has changed then. `gainer` is the name of whoever
 * looks after a service account from then on, if that is somebody else.
 */
export const useReason = (gainer?: string) => {
  const [question, setQuestion] = useState<TQuestion | null>(null);

  const withReason = useCallback(async <T,>(call: (reason?: string) => Promise<T>): Promise<T | null> => {
    try {
      return await call();
    } catch (refusal) {
      if ((refusal as TPzError).code !== "reason_required") throw refusal;
      const reason = await new Promise<string | null>((answer) =>
        setQuestion({ refusal: refusal as TPzError, answer })
      );
      setQuestion(null);
      return reason === null ? null : call(reason);
    }
  }, []);

  return { withReason, reasonDialog: question && <ReasonDialog {...question} gainer={gainer} /> };
};

function ReasonDialog({ refusal, answer, gainer }: TQuestion & { gainer?: string }) {
  const { t } = useTranslation();
  const [reason, setReason] = useState("");
  const gains = ((refusal.details.grows ?? []) as TGrowth[]).map(({ kind, place, label }) => {
    if (gainer && kind === "looks_after")
      return t("pz-access:gains.looks_after_other", { gainer: isolated(gainer), name: isolated(label ?? "") });
    const what = kind === "permissions" ? Object.keys(place ?? {})[0] : kind;
    return t(`pz-access:gains.${what}`, { name: label ?? t("pz-access:gains.unknown") });
  });

  return (
    <Dialog open onOpenChange={(open) => !open && answer(null)}>
      <DialogContent size="sm">
        <form
          className="contents"
          onSubmit={(event) => {
            event.preventDefault();
            // The window can be drawn inside another form.
            event.stopPropagation();
            if (reason.trim()) answer(reason.trim());
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-access:reason.title")}</DialogTitle>
                <DialogDescription>{refusal.message}</DialogDescription>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4 pb-2">
                <ul className="list-disc ps-5 text-body-xs-regular text-secondary">
                  {[...new Set(gains)].map((gain) => (
                    <li key={gain}>{gain}</li>
                  ))}
                </ul>
                <TextAreaField
                  size="lg"
                  label={t("pz-access:reason.label")}
                  rows={3}
                  maxLength={1000}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                />
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={() => answer(null)} />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-access:reason.save")}
              disabled={!reason.trim()}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
