// SPDX-License-Identifier: AGPL-3.0-only

import type { FormEvent, ReactNode } from "react";
import Link from "next/link";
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
  about?: string;
  /** What the button does. */
  save: string;
  isSaving: boolean;
  isDisabled?: boolean;
  error?: string;
  onSave: () => Promise<void>;
  onClose: () => void;
  children: ReactNode;
};

/** The frame of every form about tokens and service accounts. */
export function FormWindow({ title, about, save, isSaving, isDisabled, error, onSave, onClose, children }: Props) {
  const { t } = useTranslation();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    // React passes the event on to a form that this window was opened from.
    event.stopPropagation();
    if (!isSaving) void onSave();
  };
  return (
    <Dialog open onOpenChange={(open) => !open && !isSaving && onClose()}>
      <DialogContent size="sm">
        <form className="contents" onSubmit={submit} noValidate>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{title}</DialogTitle>
                {about && <DialogDescription>{about}</DialogDescription>}
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-6 pb-2">{children}</div>
            </DialogBody>
          </DialogMain>
          {error && (
            <p role="alert" className="px-4 pb-3 text-body-xs-regular text-danger-primary">
              {error}
            </p>
          )}
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("cancel")}
              disabled={isSaving}
              onClick={onClose}
            />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={save}
              loading={isSaving}
              disabled={isDisabled}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}

type TRow = { name: string; kind?: string; href?: string };

/** What somebody should look at after a change that is done. */
export function ListWindow({
  title,
  about,
  rows,
  onClose,
}: {
  title: string;
  about: string;
  rows: TRow[];
  onClose: () => void;
}) {
  const { t } = useTranslation();
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{title}</DialogTitle>
              <DialogDescription>{about}</DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <ul className="flex flex-col divide-y divide-subtle pb-2">
              {rows.map(({ name, kind, href }, index) => (
                // Two rows can say the same, and none of them moves.
                // oxlint-disable-next-line react/no-array-index-key
                <li key={index} className="flex items-baseline justify-between gap-3 py-2">
                  <bdi className="min-w-0 text-body-xs-regular break-words text-primary">
                    {href ? (
                      <Link href={href} className="text-accent-primary hover:underline">
                        {name}
                      </Link>
                    ) : (
                      name
                    )}
                  </bdi>
                  {kind && <span className="shrink-0 text-caption-md-regular text-tertiary">{kind}</span>}
                </li>
              ))}
            </ul>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="primary" size="md" stretch="auto" label={t("pz-tokens:secret.done")} onClick={onClose} />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
