// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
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
import { useTranslation } from "@plane/i18n";
import { isolated } from "@/projectzero/i18n/label";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TLeave } from "./leave.service";
import { useLeave } from "./use-leave";
import { useLeaveForm } from "./use-leave-form";

type Props = { person: { id: string; name: string }; onClose: () => void };

/** The leave of somebody else, for whoever manages people. */
export function LeaveDialog({ person, onClose }: Props) {
  const { t } = useTranslation();
  const { data: leave, error, mutate } = useLeave(person.id);
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="sm">
        {leave !== undefined ? (
          <Form person={person} leave={leave} onClose={onClose} />
        ) : (
          <DialogMain>
            <Heading name={person.name} />
            <DialogBody>
              {error ? (
                <CouldNotLoad title={t("pz-leave:could_not_load")} retry={mutate} />
              ) : (
                <div aria-hidden="true" className="mb-4 h-44 animate-pulse rounded-md bg-layer-1" />
              )}
            </DialogBody>
          </DialogMain>
        )}
      </DialogContent>
    </Dialog>
  );
}

function Heading({ name }: { name: string }) {
  const { t } = useTranslation();
  return (
    <DialogHeader>
      <DialogHeading>
        <DialogTitle>{t("pz-leave:of", { name: isolated(name) })}</DialogTitle>
      </DialogHeading>
    </DialogHeader>
  );
}

function Form({ person, leave, onClose }: Props & { leave: TLeave | null }) {
  const { t } = useTranslation();
  const { fields, dialog, isBusy, isSame, save, end } = useLeaveForm(leave, person.id);
  const closeAfter = async (call: () => Promise<boolean>) => {
    if (await call()) onClose();
  };
  return (
    <>
      <DialogMain>
        <Heading name={person.name} />
        <DialogBody>
          <div className="pb-2">{fields}</div>
        </DialogBody>
      </DialogMain>
      <DialogActions>
        {leave ? (
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t(leave.now ? "pz-leave:end" : "pz-leave:remove")}
            disabled={isBusy}
            onClick={() => void closeAfter(end)}
          />
        ) : (
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
        )}
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-leave:save")}
          loading={isBusy}
          disabled={isSame}
          onClick={() => void closeAfter(save)}
        />
      </DialogActions>
      {dialog}
    </>
  );
}
