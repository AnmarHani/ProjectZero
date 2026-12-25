// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import type { ReactNode } from "react";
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
import type { TPzError } from "@/projectzero/services/pz-api.service";

type Props = {
  title: string;
  label: string;
  close: () => void;
  save: () => Promise<void>;
  problem?: string;
  disabled?: boolean;
  danger?: boolean;
  children: ReactNode;
};

export function StatusDialog({ title, label, close, save, problem, disabled, danger, children }: Props) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !busy) close();
      }}
    >
      <DialogContent size="md">
        <form
          onSubmit={async (event) => {
            event.preventDefault();
            if (busy || disabled) return;
            setBusy(true);
            setError("");
            try {
              await save();
            } catch (failure) {
              setError((failure as TPzError).message || t("pz-statuses:could_not_save"));
            } finally {
              setBusy(false);
            }
          }}
          className="flex min-h-0 flex-1 flex-col"
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{title}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <fieldset disabled={busy} className="flex min-w-0 flex-col gap-4">
                {children}
                {(error || problem) && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {error || problem}
                  </p>
                )}
              </fieldset>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              type="button"
              size="md"
              variant="secondary"
              stretch="auto"
              label={t("cancel")}
              onClick={close}
              disabled={busy}
            />
            <Button
              type="submit"
              size="md"
              variant={danger ? "danger" : "primary"}
              stretch="auto"
              label={label}
              disabled={busy || disabled}
              loading={busy}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
