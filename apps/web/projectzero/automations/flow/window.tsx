// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ReactNode } from "react";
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
import { useTranslation } from "@plane/i18n";

type Props = {
  title: string;
  about?: ReactNode;
  size?: "sm" | "md" | "lg" | "xl";
  close: () => void;
  busy?: boolean;
  error?: string;
  /** With an action the window is a form, and the button at the left takes it back. */
  act?: () => void;
  actions?: ReactNode;
  children: ReactNode;
};

/** The windows of the automations. */
export function Window({ title, about, size = "md", close, busy = false, error, act, actions, children }: Props) {
  const { t } = useTranslation();
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && close()}>
      <DialogContent size={size}>
        <form
          className="flex min-h-0 flex-1 flex-col"
          onSubmit={(event) => {
            event.preventDefault();
            act?.();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>
                  <bdi className="wrap-anywhere">{title}</bdi>
                </DialogTitle>
                {about && <DialogDescription>{about}</DialogDescription>}
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex min-w-0 flex-col gap-4 pb-2 wrap-anywhere">
                {children}
                {error && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {error}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t(act ? "common.cancel" : "close")}
              disabled={busy}
              onClick={close}
            />
            {actions}
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
