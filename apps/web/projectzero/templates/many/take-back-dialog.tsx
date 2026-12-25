// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogMain,
  DialogContent,
  DialogActions,
  DialogHeading,
  DialogTitle,
  DialogDescription,
  DialogHeader,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { dateAndTime } from "../../i18n/dates";
import { isolated } from "../../i18n/label";
import type { TPzError } from "../../services/pz-api.service";
import { templateService } from "../../services/template.service";
import type { TRun } from "../../services/template.service";

export function TakeBackDialog({
  run,
  onClose,
  onDone,
}: {
  run: TRun;
  onClose: () => void;
  onDone: (result: TRun) => void;
}) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const undo = async () => {
    setBusy(true);
    setFailure("");
    try {
      onDone(await templateService.undoRun(run.id));
    } catch (error) {
      setFailure((error as TPzError).message || t("pz-common:try_again"));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !busy) onClose();
      }}
    >
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-templates:run.ask")}</DialogTitle>
              <DialogDescription>
                {t(`pz-templates:run.undo.${run.kind}`, {
                  project: isolated(run.project?.name ?? ""),
                  count: run.item_count,
                  rows: run.done,
                })}{" "}
                {t("pz-templates:run.consequences", { time: run.undo_until ? dateAndTime(run.undo_until) : "" })}
              </DialogDescription>
            </DialogHeading>
          </DialogHeader>
          {failure && (
            <p role="alert" className="text-body-sm-regular text-danger-primary">
              {failure}
            </p>
          )}
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} disabled={busy} onClick={onClose} />
          <Button
            variant="danger"
            size="md"
            stretch="auto"
            label={t("pz-templates:run.take_back")}
            loading={busy}
            disabled={busy}
            onClick={() => void undo()}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
