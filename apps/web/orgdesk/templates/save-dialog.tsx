// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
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
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useAppRouter } from "@/hooks/use-app-router";
import { NameFields, trimNames } from "@/orgdesk/components/name-fields";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TSavePreview } from "@/orgdesk/services/template.service";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import type { TSaveSource } from "./save-as.store";

const ARABIC = /[\u0600-\u06FF]/;

/** The dialog "Save as template", once for every page behind sign-in. */
export const OrgdeskSaveAsTemplateRoot = observer(function OrgdeskSaveAsTemplateRoot() {
  const { saveAsTemplate } = useOrgdesk();
  const { source } = saveAsTemplate;
  if (!source) return null;
  return <SaveDialog key={`${source.kind}:${source.id}`} source={source} onClose={saveAsTemplate.close} />;
});

type Props = { source: TSaveSource; onClose: () => void };

/** What would be kept and what left out comes from the server before anything is saved (FR-24.45). */
function SaveDialog({ source, onClose }: Props) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug } = useParams();
  const title = source.title.trim();
  const [names, setNames] = useState(ARABIC.test(title) ? { en: "", ar: title } : { en: title, ar: "" });
  const [asVariables, setAsVariables] = useState(true);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");

  const ask = (people: boolean) =>
    templateService.previewSave({ source: { kind: source.kind, id: source.id }, people_as_variables: people });
  // People are counted by turning them into variables; without that they are left out.
  const { data, error, mutate } = useSWR(["od-template-save", source.kind, source.id], async () => {
    const [plain, withPeople] = await Promise.all([ask(false), ask(true)]);
    return { plain, withPeople };
  });
  const people = data?.withPeople.counts.variables ?? 0;
  const shown: TSavePreview | undefined = data && (asVariables && people ? data.withPeople : data.plain);
  const named = trimNames(names);

  const save = async () => {
    setBusy(true);
    setFailure("");
    try {
      const saved = await templateService.save({
        source: { kind: source.kind, id: source.id },
        name: named,
        people_as_variables: asVariables && people > 0,
      });
      onClose();
      setToast({
        type: "success",
        title: t("od-templates:save.saved", { name: saved.name.label }),
        actionItems: [
          {
            label: t("od-templates:save.open"),
            onClick: () => router.push(`/${String(workspaceSlug)}/templates/${saved.id}`),
            primary: true,
          },
        ],
      });
    } catch (refusal) {
      setFailure((refusal as TOdError).message || t("od-common:try_again"));
    } finally {
      setBusy(false);
    }
  };

  const copied = () => {
    if (!shown) return "";
    const { items = 0, cycles = 0, modules = 0 } = shown.counts;
    if (source.kind === "project") return t("od-templates:save.copied.project", { items, cycles, modules });
    return t(`od-templates:save.copied.${source.kind}`, { count: items });
  };

  const body = () => {
    if (error && !data)
      return (
        <div className="flex flex-col items-start gap-3">
          <p className="text-body-sm-regular text-danger-primary" role="alert">
            {(error as TOdError).message || t("od-templates:save.could_not_read")}
          </p>
          <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={() => mutate()} />
        </div>
      );
    if (!shown) return <p className="text-body-sm-regular text-tertiary">{t("od-templates:save.reading")}</p>;
    return (
      <div className="flex flex-col gap-4">
        <div className="flex flex-col gap-3">
          <NameFields value={names} onChange={setNames} />
        </div>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-3 text-body-sm-regular">
          <dt className="text-body-sm-medium text-primary">{t("od-templates:save.copied_heading")}</dt>
          <dd className="flex flex-col gap-1 text-secondary">
            <span>{copied()}</span>
            <span>{t("od-templates:save.dates")}</span>
          </dd>
          <dt className="text-body-sm-medium text-primary">{t("od-templates:save.not_copied_heading")}</dt>
          <dd className="flex flex-col gap-1 text-secondary">
            {shown.left_out.map(({ what, label }) => (
              <span key={what}>{label}</span>
            ))}
            <span>{shown.never_saved}</span>
          </dd>
        </dl>
        {people > 0 && (
          // The field brings 8 px of its own.
          <div className="-ms-2">
            <CheckboxField
              size="lg"
              label={t("od-templates:save.people", { count: people })}
              description={t("od-templates:save.people_text")}
              checked={asVariables}
              onCheckedChange={(checked) => setAsVariables(!!checked)}
            />
          </div>
        )}
        {failure && (
          <p className="text-body-sm-regular text-danger-primary" role="alert">
            {failure}
          </p>
        )}
      </div>
    );
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="md">
        <form
          className="contents"
          onSubmit={(event) => {
            event.preventDefault();
            event.stopPropagation();
            if (shown && (named.en || named.ar)) void save();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("od-templates:save.title", { name: title })}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="pb-2">{body()}</div>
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
              label={t("od-templates:save.submit")}
              loading={busy}
              disabled={!shown || !(named.en || named.ar)}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
