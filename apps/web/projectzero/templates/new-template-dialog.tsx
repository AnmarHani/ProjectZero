// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useParams } from "react-router";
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
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { useAppRouter } from "@/hooks/use-app-router";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { templateService } from "@/projectzero/services/template.service";
import type { TTemplateKind } from "@/projectzero/services/template.service";
import { templateNames } from "./assistant";

type Props = {
  onClose: () => void;
  /** The assistant offers only private work-item drafts. */
  assistant?: { name: string; onCreated: () => void };
};

const KINDS: TTemplateKind[] = ["work_item", "cycle", "project"];

/** An empty template, private to whoever makes it, opened in its editor. */
export function NewTemplateDialog({ onClose, assistant }: Props) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug = "" } = useParams();
  const [kind, setKind] = useState<TTemplateKind>("work_item");
  const [names, setNames] = useState(() => templateNames(assistant?.name ?? ""));
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const named = trimNames(names);

  const create = async () => {
    setBusy(true);
    setFailure("");
    try {
      const made = await templateService.create({ kind, name: named });
      assistant?.onCreated();
      router.push(`/${String(workspaceSlug)}/templates/${made.id}`);
    } catch (refusal) {
      setFailure((refusal as TPzError).message || t("pz-common:try_again"));
      setBusy(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="md">
        <form
          className="contents"
          onSubmit={(event) => {
            event.preventDefault();
            event.stopPropagation();
            if (!busy && (named.en || named.ar)) void create();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-templates:new.title")}</DialogTitle>
                {assistant && <DialogDescription>{t("pz-templates:assistant.draft")}</DialogDescription>}
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-3 pb-2">
                {!assistant && (
                  <SelectField
                    size="lg"
                    label={t("pz-templates:new.kind")}
                    value={kind}
                    onValueChange={(value) => value && setKind(value as TTemplateKind)}
                    options={KINDS.map((one) => ({
                      value: one,
                      label: t(`pz-templates:kind.${one}`),
                      description: t(`pz-templates:new.about.${one}`),
                    }))}
                  />
                )}
                <NameFields value={names} onChange={setNames} />
                {failure && (
                  <p className="text-body-sm-regular text-danger-primary" role="alert">
                    {failure}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <p className="me-auto text-body-xs-regular text-tertiary">{t("pz-templates:save.private")}</p>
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
              label={t("pz-templates:new.submit")}
              loading={busy}
              disabled={!(named.en || named.ar)}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
