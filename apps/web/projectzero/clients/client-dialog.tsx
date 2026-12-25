// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useRef, useState } from "react";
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
import { InputField } from "@makeplane/propel/components/input-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import { clientsService } from "@/projectzero/services/clients.service";
import type { TClient, TContact } from "@/projectzero/services/clients.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { ClientLogo } from "./client-logo";
import { ContactsEditor } from "./contacts-editor";
import { cleaned, contactProblem } from "./contacts";

const NAME_LENGTH = 120;
const NOTES_LENGTH = 5000;
const LOGO_TYPES = "image/png,image/jpeg,image/webp,image/svg+xml";

type Props = {
  /** The client to change. Without one a new client is made. */
  client?: TClient;
  onClose: () => void;
  onSaved: (client: TClient) => void;
};

/** A client's name, logo, notes and contacts, for whoever manages clients. */
export function ClientDialog({ client, onClose, onSaved }: Props) {
  const { t } = useTranslation();
  const logoId = useId();
  const file = useRef<HTMLInputElement>(null);
  const [name, setName] = useState(client?.name ?? "");
  const [notes, setNotes] = useState(client?.notes ?? "");
  const [contacts, setContacts] = useState<TContact[]>(client?.contacts ?? []);
  // A file to put in, null to take the one there away, undefined to leave it.
  const [logo, setLogo] = useState<File | null | undefined>(undefined);
  const [wasTried, setWasTried] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const shownLogo = logo === undefined ? client?.logo_url : null;

  const save = async () => {
    setWasTried(true);
    if (!name.trim() || contacts.some((contact) => contactProblem(contact))) return;
    setBusy(true);
    setFailure("");
    try {
      const values = { name: name.trim(), notes, contacts: cleaned(contacts) };
      let saved = client ? await clientsService.change(client.id, values) : await clientsService.create(values);
      if (logo) saved = await clientsService.setLogo(saved.id, logo);
      else if (logo === null && client?.logo_url) saved = await clientsService.removeLogo(saved.id);
      onSaved(saved);
    } catch (refusal) {
      setFailure((refusal as TPzError).message || t("pz-common:try_again"));
      setBusy(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="lg">
        <form
          className="contents"
          onSubmit={(event) => {
            event.preventDefault();
            event.stopPropagation();
            if (!busy) void save();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t(client ? "pz-clients:form.change_title" : "pz-clients:form.new_title")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="@container flex flex-col gap-5 pb-2">
                <InputField
                  size="lg"
                  orientation="vertical"
                  dir="auto"
                  maxLength={NAME_LENGTH}
                  label={t("pz-clients:form.name")}
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  error={wasTried && !name.trim() ? t("pz-clients:form.name_needed") : undefined}
                  // The window opens to be typed in.
                  // oxlint-disable-next-line jsx-a11y/no-autofocus
                  autoFocus
                />
                <div role="group" aria-labelledby={logoId} className="flex flex-col gap-2">
                  <span id={logoId} className="text-body-sm-medium text-primary">
                    {t("pz-clients:form.logo")}
                  </span>
                  <div className="flex flex-wrap items-center gap-3">
                    {shownLogo || logo ? (
                      logo ? (
                        <span className="text-body-xs-regular text-secondary">{logo.name}</span>
                      ) : (
                        client && <ClientLogo client={client} size="lg" />
                      )
                    ) : null}
                    <input
                      ref={file}
                      type="file"
                      accept={LOGO_TYPES}
                      className="hidden"
                      onChange={(event) => {
                        setLogo(event.target.files?.[0] ?? undefined);
                        event.target.value = "";
                      }}
                    />
                    <Button
                      variant="secondary"
                      size="md"
                      stretch="auto"
                      label={t(shownLogo || logo ? "pz-clients:form.logo_change" : "pz-clients:form.logo_choose")}
                      onClick={() => file.current?.click()}
                    />
                    {(shownLogo || logo) && (
                      <Button
                        variant="ghost"
                        size="sm"
                        stretch="auto"
                        label={t("pz-clients:form.logo_remove")}
                        onClick={() => setLogo(null)}
                      />
                    )}
                  </div>
                  <p className="text-body-xs-regular text-tertiary">{t("pz-clients:form.logo_help")}</p>
                </div>
                <TextAreaField
                  size="lg"
                  rows={4}
                  dir="auto"
                  maxLength={NOTES_LENGTH}
                  label={t("pz-clients:form.notes")}
                  value={notes}
                  onChange={(event) => setNotes(event.target.value)}
                />
                <ContactsEditor contacts={contacts} onChange={setContacts} showsProblems={wasTried} />
                {failure && (
                  <p className="text-body-sm-regular text-danger-primary" role="alert">
                    {failure}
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
              label={t("cancel")}
              disabled={busy}
              onClick={onClose}
            />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={t(client ? "save" : "pz-clients:form.create")}
              loading={busy}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
