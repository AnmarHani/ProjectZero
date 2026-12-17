// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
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
import { useReason } from "@/orgdesk/components/reason-dialog";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { peopleService } from "@/orgdesk/services/people.service";
import type { TMemberRow } from "@/orgdesk/services/people.service";
import { OrgdeskManagerSelect } from "./manager-select";

type Props = { slug: string; person: TMemberRow; onChanged: () => Promise<unknown>; onClose: () => void };

/** Whom a person reports to. Requests go to the manager for approval, so a change can give access. */
export function ManagerDialog({ slug, person, onChanged, onClose }: Props) {
  const { t } = useTranslation();
  const { withReason, reasonDialog } = useReason();
  const [manager, setManager] = useState(person.od.manager);
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);

  const save = async () => {
    setIsSaving(true);
    setError(undefined);
    try {
      const saved = await withReason((reason) =>
        peopleService.setManager(slug, person.id, manager?.id ?? null, reason)
      );
      if (saved) {
        await onChanged();
        return onClose();
      }
    } catch (refusal) {
      setError((refusal as TOdError).message || t("od-common:try_again"));
    }
    setIsSaving(false);
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("od-people:manager_of", { name: person.member.display_name })}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="pb-2">
              <OrgdeskManagerSelect
                value={manager}
                onChange={(next) => {
                  setManager(next);
                  setError(undefined);
                }}
                hint={t("od-people:manager_about")}
                error={error}
                disabled={isSaving}
              />
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("save")}
            loading={isSaving}
            disabled={manager?.id === person.od.manager?.id}
            onClick={() => void save()}
          />
        </DialogActions>
      </DialogContent>
      {reasonDialog}
    </Dialog>
  );
}
