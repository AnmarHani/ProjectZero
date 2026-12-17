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
import type { TOdError } from "@/orgdesk/services/od-api.service";

/** What the person would gain. The label is null when they may not know the name. */
type TGrowth = {
  kind: "permissions" | "group" | "department" | "manages" | "resolves" | "views" | "approves";
  place?: Record<string, unknown>;
  label: string | null;
};
type TQuestion = { refusal: TOdError; answer: (reason: string | null) => void };

/**
 * For every call that can give the person who makes it more access. The server then refuses it with
 * `reason_required`; this asks for the reason and sends the same call again.
 *
 *     const { withReason, reasonDialog } = useReason();
 *     await withReason((reason) => service.change(id, { ...values, reason }));
 *
 * The answer is null when the person closes the window, and nothing has changed then.
 */
export const useReason = () => {
  const [question, setQuestion] = useState<TQuestion | null>(null);

  const withReason = useCallback(async <T,>(call: (reason?: string) => Promise<T>): Promise<T | null> => {
    try {
      return await call();
    } catch (refusal) {
      if ((refusal as TOdError).code !== "reason_required") throw refusal;
      const reason = await new Promise<string | null>((answer) =>
        setQuestion({ refusal: refusal as TOdError, answer })
      );
      setQuestion(null);
      return reason === null ? null : call(reason);
    }
  }, []);

  return { withReason, reasonDialog: question && <ReasonDialog {...question} /> };
};

function ReasonDialog({ refusal, answer }: TQuestion) {
  const { t } = useTranslation();
  const [reason, setReason] = useState("");
  const gains = ((refusal.details.grows ?? []) as TGrowth[]).map(({ kind, place, label }) => {
    const what = kind === "permissions" ? Object.keys(place ?? {})[0] : kind;
    return t(`od-access:gains.${what}`, { name: label ?? t("od-access:gains.unknown") });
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
                <DialogTitle>{t("od-access:reason.title")}</DialogTitle>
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
                  label={t("od-access:reason.label")}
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
              label={t("od-access:reason.save")}
              disabled={!reason.trim()}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
