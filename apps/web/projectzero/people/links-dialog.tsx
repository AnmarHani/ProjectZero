// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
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
import { copyTextToClipboard, renderFormattedDate } from "@plane/utils";
import { useInstance } from "@/hooks/store/use-instance";
import type { TNewInvitation } from "@/projectzero/services/people.service";

const ALL = "all";

/** The links of new invitations, this once: the server keeps none of them. */
export const LinksDialog = observer(function LinksDialog(props: {
  invitations: TNewInvitation[];
  onClose: () => void;
}) {
  const { invitations, onClose } = props;
  const { t } = useTranslation();
  const { config } = useInstance();
  const [copied, setCopied] = useState("");

  const copy = async (id: string, text: string) => {
    await copyTextToClipboard(text);
    setCopied(id);
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-people:links.title", { count: invitations.length })}</DialogTitle>
              <DialogDescription>
                {t(config?.is_smtp_configured ? "pz-people:links.with_email" : "pz-people:links.without_email")}{" "}
                {t("pz-people:links.once", { date: renderFormattedDate(invitations[0].expires_at) ?? "" })}
              </DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <ul className="flex flex-col divide-y divide-subtle pb-2">
              {invitations.map(({ id, email, link }) => (
                <li key={id} className="flex items-center justify-between gap-3 py-2">
                  <bdi className="min-w-0 truncate text-body-xs-regular text-primary">{email}</bdi>
                  <Button
                    variant="secondary"
                    size="sm"
                    stretch="auto"
                    label={t(copied === id ? "pz-people:links.copied" : "pz-people:links.copy")}
                    aria-label={t("pz-people:links.copy_for", { email })}
                    onClick={() => void copy(id, link)}
                  />
                </li>
              ))}
            </ul>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          {invitations.length > 1 && (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t(copied === ALL ? "pz-people:links.copied" : "pz-people:links.copy_all")}
              onClick={() => void copy(ALL, invitations.map(({ email, link }) => `${email}\t${link}`).join("\n"))}
            />
          )}
          <Button variant="primary" size="md" stretch="auto" label={t("pz-people:links.done")} onClick={onClose} />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
});
