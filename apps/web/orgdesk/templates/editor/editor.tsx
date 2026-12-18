// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useParams } from "react-router";
import useSWR from "swr";
import { Badge } from "@makeplane/propel/components/badge";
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
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { useAppRouter } from "@/hooks/use-app-router";
import { NameFields, trimNames } from "@/orgdesk/components/name-fields";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TTemplateDetail } from "@/orgdesk/services/template.service";
import { emptyDraft, problemsBy } from "../draft";
import type { TProblem, TProblemsBy } from "../draft";
import { RepeatDialog } from "../repeat/repeat-dialog";
import { ShareTemplateDialog } from "../share-dialog";
import { UseTemplateDialog } from "../use-dialog";
import { Outline } from "./outline";
import { PreviewPanel } from "./preview-panel";
import { useDraft } from "./use-draft";
import type { TDraft } from "./use-draft";
import { VariablesPanel } from "./variables-panel";

const failed = (title: string, refusal: unknown, retry: string) =>
  setToast({ type: "error", title, message: (refusal as TOdError).message || retry });

/** Name and description in both languages, saved at once: they are not part of a version. */
function DetailsDialog({ draft, onClose }: { draft: TDraft; onClose: () => void }) {
  const { t } = useTranslation();
  const { template, setTemplate } = draft;
  const [names, setNames] = useState({ en: template.name.en, ar: template.name.ar });
  const [about, setAbout] = useState({ en: template.description.en, ar: template.description.ar });
  const [busy, setBusy] = useState(false);
  const named = trimNames(names);

  const save = async () => {
    setBusy(true);
    try {
      const answer = await templateService.change(template.id, { name: named, description: trimNames(about) });
      setTemplate((now) => ({ ...now, name: answer.name, description: answer.description }));
      onClose();
    } catch (refusal) {
      failed(t("od-templates:not_changed"), refusal, t("od-common:try_again"));
    } finally {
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
            if (named.en || named.ar) void save();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("od-templates:editor.details")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-3 pb-2">
                <NameFields value={names} onChange={setNames} />
                <TextAreaField
                  size="lg"
                  dir="ltr"
                  label={t("od-templates:editor.description_en")}
                  value={about.en}
                  maxLength={2000}
                  onChange={(event) => setAbout((now) => ({ ...now, en: event.target.value }))}
                />
                <TextAreaField
                  size="lg"
                  dir="rtl"
                  lang="ar"
                  label={t("od-templates:editor.description_ar")}
                  value={about.ar}
                  maxLength={2000}
                  onChange={(event) => setAbout((now) => ({ ...now, ar: event.target.value }))}
                />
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
              label={t("common.actions.save")}
              loading={busy}
              disabled={!(named.en || named.ar)}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Earlier versions, each of which can be taken back as the draft and published again. */
function VersionsDialog({ draft, onClose }: { draft: TDraft; onClose: () => void }) {
  const { t } = useTranslation();
  const { template } = draft;
  const { data, error, mutate } = useSWR(["od-template-versions", template.id], () =>
    templateService.versions(template.id)
  );
  const [busy, setBusy] = useState<number | null>(null);

  const restore = async (number: number) => {
    setBusy(number);
    try {
      if (!(await draft.saveNow())) return;
      draft.read(await templateService.restore(template.id, number, draft.revision()));
      setToast({ type: "success", title: t("od-templates:editor.versions.restored", { number }) });
      onClose();
    } catch (refusal) {
      failed(t("od-templates:editor.versions.not_restored"), refusal, t("od-common:try_again"));
    } finally {
      setBusy(null);
    }
  };

  const body = () => {
    if (error && !data)
      return (
        <div className="flex flex-col items-start gap-3">
          <p className="text-body-sm-regular text-danger-primary" role="alert">
            {t("od-templates:editor.versions.could_not_load")}
          </p>
          <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={() => mutate()} />
        </div>
      );
    if (!data) return <p className="text-body-sm-regular text-tertiary">{t("od-templates:editor.versions.loading")}</p>;
    if (data.results.length === 0)
      return <p className="text-body-sm-regular text-secondary">{t("od-templates:editor.versions.none")}</p>;
    return (
      <ul className="flex flex-col">
        {data.results.map((version) => (
          <li key={version.number} className="flex items-center gap-3 border-b border-subtle py-2">
            <div className="flex min-w-0 flex-1 flex-col">
              <span className="text-body-sm-medium text-primary">
                {t("od-templates:version.number", { number: version.number })}
                {version.current && ` · ${t("od-templates:editor.versions.current")}`}
              </span>
              <span className="text-body-xs-regular text-secondary">
                {t("od-templates:editor.versions.published", {
                  date: renderFormattedDate(version.published_at) ?? "",
                  name: version.published_by?.display_name ?? t("od-templates:left"),
                })}
              </span>
            </div>
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("od-templates:editor.versions.restore")}
              loading={busy === version.number}
              disabled={busy !== null}
              onClick={() => void restore(version.number)}
            />
          </li>
        ))}
      </ul>
    );
  };

  return (
    <Dialog open onOpenChange={(open) => !open && busy === null && onClose()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("od-templates:editor.versions.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-3 pb-2">
              <p className="text-body-sm-regular text-secondary">{t("od-templates:editor.versions.about")}</p>
              {body()}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("common.close")} onClick={onClose} />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}

/** The line in the header that says where the draft stands (design 11.14, "Draft and Publish"). */
function SaveLine({ draft }: { draft: TDraft }) {
  const { t } = useTranslation();
  const { template, state } = draft;
  if (state === "stale")
    return (
      <div className="flex flex-wrap items-center gap-2 text-body-sm-regular text-warning-primary" role="alert">
        <span>{t("od-templates:editor.save.stale")}</span>
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("od-templates:editor.save.load_theirs")}
          onClick={() => void draft.loadTheirs()}
        />
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("od-templates:editor.save.keep_mine")}
          onClick={draft.keepMine}
        />
      </div>
    );
  if (state === "failed")
    return (
      <div className="flex flex-wrap items-center gap-2 text-body-sm-regular text-danger-primary" role="alert">
        <span>{t("od-templates:editor.save.failed")}</span>
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("common.retry")}
          onClick={() => void draft.saveNow()}
        />
      </div>
    );
  const text = () => {
    if (state === "saving" || state === "changed") return t("od-templates:editor.save.saving");
    if (template.has_draft) return t("od-templates:editor.save.draft");
    if (template.version) return t("od-templates:editor.save.published", { number: template.version.number });
    return t("od-templates:editor.save.empty");
  };
  return (
    <p className="text-body-sm-regular text-secondary" aria-live="polite">
      {text()}
    </p>
  );
}

type TPanel = "variables" | "preview";

/** A template's own page: its work items as an outline, its variables, and publishing (design 11.14, "The editor"). */
export function TemplateEditor({ first }: { first: TTemplateDetail }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug = "" } = useParams();
  const draft = useDraft(first);
  const { template, doc, state } = draft;
  const readOnly = !template.can.change;
  const [panel, setPanel] = useState<TPanel>("variables");
  // Kept by work item number and variable key, so they stay at their place while the person corrects them.
  const [found, setFound] = useState<TProblemsBy>(() => problemsBy(first.draft ?? emptyDraft(first.kind), []));
  const [asking, setAsking] = useState<"publish" | "details" | "versions" | "use" | "repeat" | "share" | null>(null);
  const [busy, setBusy] = useState(false);
  const nextNumber = (template.version?.number ?? 0) + 1;

  const publish = async () => {
    setBusy(true);
    try {
      if (!(await draft.saveNow())) return;
      const { version } = await templateService.publish(template.id);
      setFound(problemsBy(doc, []));
      draft.read(await templateService.read(template.id));
      setToast({ type: "success", title: t("od-templates:editor.publish.done", { number: version.number }) });
    } catch (refusal) {
      const { code, details } = refusal as TOdError;
      if (code === "template_has_problems") {
        const listed = (details.problems ?? []) as TProblem[];
        setFound(problemsBy(doc, listed));
        setToast({
          type: "error",
          title: t("od-templates:editor.publish.to_correct", { count: listed.length }),
        });
      } else failed(t("od-templates:editor.publish.failed"), refusal, t("od-common:try_again"));
    } finally {
      setBusy(false);
      setAsking(null);
    }
  };

  const duplicate = async () => {
    try {
      const copy = await templateService.duplicate(template.id);
      router.push(`/${String(workspaceSlug)}/templates/${copy.id}`);
    } catch (refusal) {
      failed(t("od-templates:not_duplicated"), refusal, t("od-common:try_again"));
    }
  };

  const canPublish = !readOnly && (template.has_draft || state !== "saved");

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3 border-b border-subtle pb-4">
        <div className="flex flex-wrap items-start gap-3">
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-h4-medium text-primary" dir="auto">
                {template.name.label || t("od-templates:editor.unnamed")}
              </h1>
              <Badge variant="neutral" size="sm" label={t(`od-templates:kind.${template.kind}`)} />
              {template.example && <Badge variant="neutral" size="sm" label={t("od-templates:example")} />}
            </div>
            {template.description.label && (
              <p className="text-body-sm-regular text-secondary" dir="auto">
                {template.description.label}
              </p>
            )}
            {!readOnly && <SaveLine draft={draft} />}
            {readOnly && <p className="text-body-sm-regular text-secondary">{t("od-templates:editor.read_only")}</p>}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {!readOnly && (
              <Button
                variant="ghost"
                size="md"
                stretch="auto"
                label={t("od-templates:editor.details")}
                onClick={() => setAsking("details")}
              />
            )}
            {!readOnly && template.version && (
              <Button
                variant="ghost"
                size="md"
                stretch="auto"
                label={t("od-templates:editor.versions.title")}
                onClick={() => setAsking("versions")}
              />
            )}
            {readOnly && template.version && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("od-templates:duplicate")}
                onClick={() => void duplicate()}
              />
            )}
            {template.can.share && !template.example && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("od-templates:share.action")}
                onClick={() => setAsking("share")}
              />
            )}
            {template.can.use && template.version && !template.hidden && template.kind !== "project" && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("od-templates:repeat.menu")}
                onClick={() => setAsking("repeat")}
              />
            )}
            {template.can.use && template.version && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("od-templates:use.action")}
                onClick={() => setAsking("use")}
              />
            )}
            {!readOnly && (
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("od-templates:editor.publish.action")}
                loading={busy}
                disabled={!canPublish || state === "stale"}
                onClick={() => setAsking("publish")}
              />
            )}
          </div>
        </div>
        {found.other.length > 0 && (
          <ul className="flex flex-col gap-0.5 text-body-sm-regular text-danger-primary" role="alert">
            {found.other.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        )}
      </header>
      <div className="@container">
        <div className="grid gap-8 @[900px]:grid-cols-[minmax(0,1fr)_22rem]">
          <Outline doc={doc} change={draft.change} readOnly={readOnly} problems={found.items} />
          <aside className="flex min-w-0 flex-col gap-3">
            <Tabs variant="underline" value={panel} onValueChange={(value) => setPanel(value as TPanel)}>
              <TabsList aria-label={t("od-templates:editor.side")}>
                <Tab value="variables" label={t("od-templates:editor.variables")} />
                <Tab value="preview" label={t("od-templates:editor.preview.title")} />
              </TabsList>
            </Tabs>
            {panel === "variables" ? (
              <VariablesPanel doc={doc} change={draft.change} readOnly={readOnly} problems={found.variables} />
            ) : (
              <PreviewPanel template={template} doc={doc} revision={draft.revision()} isSaved={state === "saved"} />
            )}
          </aside>
        </div>
      </div>
      {asking === "details" && <DetailsDialog draft={draft} onClose={() => setAsking(null)} />}
      {asking === "versions" && <VersionsDialog draft={draft} onClose={() => setAsking(null)} />}
      {asking === "repeat" && <RepeatDialog template={template} onClose={() => setAsking(null)} />}
      {asking === "share" && (
        <ShareTemplateDialog
          template={template}
          onClose={() => setAsking(null)}
          onShared={(answer) => draft.setTemplate((now) => ({ ...now, sharing: answer.sharing }))}
        />
      )}
      {asking === "use" && (
        <UseTemplateDialog
          template={template}
          onClose={() => setAsking(null)}
          onUsed={() =>
            void templateService
              .read(template.id)
              .then((answer) =>
                draft.setTemplate((now) => ({ ...now, uses: answer.uses, last_used_at: answer.last_used_at }))
              )
              .catch(() => undefined)
          }
        />
      )}
      <ConfirmDialog
        isOpen={asking === "publish"}
        isSubmitting={busy}
        variant="primary"
        title={t("od-templates:editor.publish.title", { number: nextNumber })}
        content={t("od-templates:editor.publish.text")}
        primaryButtonText={{
          default: t("od-templates:editor.publish.action"),
          loading: t("od-templates:editor.publish.publishing"),
        }}
        handleClose={() => !busy && setAsking(null)}
        handleSubmit={publish}
      />
    </div>
  );
}
