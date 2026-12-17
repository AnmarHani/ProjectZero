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
import { accessService } from "@/orgdesk/services/access.service";
import type { TEntry } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { OrgdeskRoleSelect } from "./role-select";
import { useProjectAccess } from "./use-project-access";

type Props = { workspaceSlug: string; projectId: string; onClose: () => void };

/** Gives people, groups and departments one role in the project. */
export function OrgdeskAddToProject({ workspaceSlug, projectId, onClose }: Props) {
  const { t } = useTranslation();
  const { reload } = useProjectAccess(workspaceSlug, projectId);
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
        const isAdded = await withReason((reason) =>
          accessService.addToProject(workspaceSlug, projectId, left[0], role, reason).then(() => true)
        );
        if (!isAdded) break;
        left.shift();
      }
    } catch (refusal) {
      setError((refusal as TOdError).message || t("od-common:try_again"));
    }
    await reload();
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
              <DialogTitle>{t("od-access:project.add")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-4 pb-2">
              <OrgdeskAudiencePicker
                label={t("od-access:project.who")}
                kinds={["person", "group", "department", "everyone"]}
                value={entries}
                onChange={setEntries}
                error={error ?? undefined}
                disabled={isAdding}
              />
              <div className="flex flex-col gap-1.5">
                <span className="text-body-xs-medium text-primary">{t("od-access:project.role")}</span>
                <OrgdeskRoleSelect
                  placeType="project"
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
            label={t("od-access:project.add_button")}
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
