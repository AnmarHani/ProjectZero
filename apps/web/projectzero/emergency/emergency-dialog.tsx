// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { observable, runInAction } from "mobx";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { Banner } from "@makeplane/propel/components/banner";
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
import { useAppRouter } from "@/hooks/use-app-router";
import { requestHref } from "@/projectzero/components/requests/detail/which-item";
import { emergencyService } from "@/projectzero/services/emergency.service";
import type { TOpened } from "@/projectzero/services/emergency.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

const asked = observable.box<string | null>(null);
const ask = (number: string | null) => runInAction(() => asked.set(number));

/** Asks for the reason and then opens the item with this number. The page that calls it draws `EmergencyDialog`. */
export const openEmergencyDialog = (number: string) => ask(number);

export const EmergencyDialog = observer(function EmergencyDialog() {
  const number = asked.get();
  // It does not come back on the next page.
  useEffect(() => () => ask(null), []);
  return number && <AskForReason key={number} number={number} />;
});

function AskForReason({ number }: { number: string }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const router = useAppRouter();
  const [reason, setReason] = useState("");
  const [isOpening, setIsOpening] = useState(false);
  const [problem, setProblem] = useState("");

  const show = (kind: TOpened) => {
    ask(null);
    router.push(kind === "request" ? requestHref(workspaceSlug, number) : `/${workspaceSlug}/item-view/${number}`);
  };
  const open = async (event: FormEvent) => {
    event.preventDefault();
    if (!reason.trim()) return;
    setIsOpening(true);
    setProblem("");
    try {
      show((await emergencyService.open(number, reason.trim())).kind);
    } catch (refusal) {
      const { code, message, details } = refusal as TPzError;
      if (code === "already_open") return show(details?.kind as TOpened);
      setProblem(code === "not_found" ? t("pz-emergency:unknown_number") : message || t("pz-common:try_again"));
      setIsOpening(false);
    }
  };

  return (
    <Dialog open onOpenChange={(isOpen) => !isOpen && ask(null)}>
      <DialogContent size="sm">
        <form className="contents" onSubmit={(event) => void open(event)}>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-emergency:dialog.title", { number })}</DialogTitle>
                <DialogDescription>{t("pz-emergency:dialog.reading", { number })}</DialogDescription>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4 pb-2">
                <ul className="flex list-disc flex-col gap-1 ps-5 text-body-xs-regular text-secondary">
                  <li>{t("pz-emergency:dialog.managers", { number })}</li>
                  <li>{t("pz-emergency:dialog.record")}</li>
                </ul>
                <TextAreaField
                  size="lg"
                  label={t("pz-emergency:dialog.reason")}
                  required
                  rows={3}
                  maxLength={1000}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                />
                {problem && <Banner variant="danger" placement="inline" title={problem} />}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={() => ask(null)} />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-emergency:dialog.open")}
              loading={isOpening}
              disabled={!reason.trim()}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
