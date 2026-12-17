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
import { OrgdeskAudiencePicker } from "@/orgdesk/components/audience-picker";
import { useReason } from "@/orgdesk/components/reason-dialog";
import type { TEntry, TPlaceType } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { OrgdeskRoleSelect } from "./role-select";

type Props = {
  title: string;
  placeType: TPlaceType;
  /** The server call for one person, group or department. */
  give: (entry: TEntry, role: string, reason?: string) => Promise<unknown>;
  /** Loads what is behind the window again. */
  onGiven: () => Promise<unknown>;
  onClose: () => void;
};

/** Gives people, groups and departments one role in one place. */
export function GiveRole({ title, placeType, give, onGiven, onClose }: Props) {
  const { t } = useTranslation();
  const { withReason, reasonDialog } = useReason();
  const [entries, setEntries] = useState<TEntry[]>([]);
  const [role, setRole] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isAdding, setIsAdding] = useState(false);

  const add = async () => {
    if (!role) return;
    setIsAdding(true);
    setError(null);
    const left = [...entries];
    try {
      while (left.length > 0) {
        // One at a time, so that a refusal says whom it is about: that one stays in the field.
        // oxlint-disable-next-line no-await-in-loop
        const isAdded = await withReason((reason) => give(left[0], role, reason).then(() => true));
        if (!isAdded) break;
        left.shift();
      }
    } catch (refusal) {
      setError((refusal as TOdError).message || t("od-common:try_again"));
    }
    await onGiven();
    setEntries(left);
    setIsAdding(false);
    if (left.length === 0) onClose();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{title}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-4 pb-2">
              <OrgdeskAudiencePicker
                label={t("od-access:grants.who")}
                // A role in the organization is given to people by name.
                kinds={placeType === "organization" ? ["person"] : ["person", "group", "department", "everyone"]}
                value={entries}
                onChange={setEntries}
                error={error ?? undefined}
                disabled={isAdding}
              />
              <div className="flex flex-col gap-1.5">
                <span className="text-body-xs-medium text-primary">{t("od-access:grants.role")}</span>
                <OrgdeskRoleSelect
                  placeType={placeType}
                  variant="select-md"
                  value={role}
                  onChange={setRole}
                  disabled={isAdding}
                />
              </div>
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("od-access:grants.add_button")}
            disabled={entries.length === 0 || !role}
            loading={isAdding}
            onClick={() => void add()}
          />
        </DialogActions>
      </DialogContent>
      {reasonDialog}
    </Dialog>
  );
}
