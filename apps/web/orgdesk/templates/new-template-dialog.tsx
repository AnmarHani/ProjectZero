// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useParams } from "react-router";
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
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { useAppRouter } from "@/hooks/use-app-router";
import { NameFields, trimNames } from "@/orgdesk/components/name-fields";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TTemplateKind } from "@/orgdesk/services/template.service";

const KINDS: TTemplateKind[] = ["work_item", "cycle", "project"];

/** An empty template, private to whoever makes it, opened in its editor (design 11.14). */
export function NewTemplateDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug = "" } = useParams();
  const [kind, setKind] = useState<TTemplateKind>("work_item");
  const [names, setNames] = useState({ en: "", ar: "" });
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const named = trimNames(names);

  const create = async () => {
    setBusy(true);
    setFailure("");
    try {
      const made = await templateService.create({ kind, name: named });
      router.push(`/${String(workspaceSlug)}/templates/${made.id}`);
    } catch (refusal) {
      setFailure((refusal as TOdError).message || t("od-common:try_again"));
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
            if (named.en || named.ar) void create();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("od-templates:new.title")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-3 pb-2">
                <SelectField
                  size="lg"
                  label={t("od-templates:new.kind")}
                  value={kind}
                  onValueChange={(value) => value && setKind(value as TTemplateKind)}
                  options={KINDS.map((one) => ({
                    value: one,
                    label: t(`od-templates:kind.${one}`),
                    description: t(`od-templates:new.about.${one}`),
                  }))}
                />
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
            <p className="me-auto text-body-xs-regular text-tertiary">{t("od-templates:save.private")}</p>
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
              label={t("od-templates:new.submit")}
              loading={busy}
              disabled={!(named.en || named.ar)}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
