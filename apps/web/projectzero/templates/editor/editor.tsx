// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { useBlocker, useParams } from "react-router";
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
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { templateService } from "@/projectzero/services/template.service";
import type { TRuleAsk, TTemplateDetail } from "@/projectzero/services/template.service";
import { addVariable, emptyDraft, itemsOf, problemsBy } from "../draft";
import type { TProblem, TProblemsBy } from "../draft";
import { RepeatDialog } from "../repeat/repeat-dialog";
import { ShareTemplateDialog } from "../share-dialog";
import { UseTemplateDialog } from "../use-dialog";
import { TemplateCatalog, CatalogProject } from "../fields/catalog";
import { ItemPanel } from "./item-panel";
import { ProjectTabs } from "../project/project-tabs";
import { tabForProblem } from "../project/draft";
import type { ProjectTab } from "../project/draft";
import { CycleHeader } from "../cycle/cycle-header";
import { Outline } from "./outline";
import { PreviewPanel } from "./preview-panel";
import { useDraft } from "./use-draft";
import type { TDraft } from "./use-draft";
import { VariablesPanel } from "./variables-panel";

const failed = (title: string, refusal: unknown, retry: string) =>
  setToast({ type: "error", title, message: (refusal as TPzError).message || retry });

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
      failed(t("pz-templates:not_changed"), refusal, t("pz-common:try_again"));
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
                <DialogTitle>{t("pz-templates:editor.details")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-3 pb-2">
                <NameFields value={names} onChange={setNames} />
                <TextAreaField
                  size="lg"
                  dir="ltr"
                  label={t("pz-templates:editor.description_en")}
                  value={about.en}
                  maxLength={2000}
                  onChange={(event) => setAbout((now) => ({ ...now, en: event.target.value }))}
                />
                <TextAreaField
                  size="lg"
                  dir="rtl"
                  lang="ar"
                  label={t("pz-templates:editor.description_ar")}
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
              label={t("save")}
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
  const [reading, setReading] = useState<number | null>(null);
  const {
    data: versionDoc,
    error: readError,
    mutate: retryRead,
  } = useSWR(reading ? ["pz-template-read", template.id, reading] : null, () =>
    templateService.read(template.id, reading ?? undefined)
  );
  const { data, error, mutate } = useSWR(["pz-template-versions", template.id], () =>
    templateService.versions(template.id)
  );
  const [busy, setBusy] = useState<number | null>(null);

  const restore = async (number: number) => {
    setBusy(number);
    try {
      if (!(await draft.saveNow())) return;
      draft.read(await templateService.restore(template.id, number, draft.revision()));
      setToast({ type: "success", title: t("pz-templates:editor.versions.restored", { number }) });
      onClose();
    } catch (refusal) {
      failed(t("pz-templates:editor.versions.not_restored"), refusal, t("pz-common:try_again"));
    } finally {
      setBusy(null);
    }
  };

  const body = () => {
    if (error && !data)
      return (
        <div className="flex flex-col items-start gap-3">
          <p className="text-body-sm-regular text-danger-primary" role="alert">
            {t("pz-templates:editor.versions.could_not_load")}
          </p>
          <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={() => mutate()} />
        </div>
      );
    if (!data) return <p className="text-body-sm-regular text-tertiary">{t("pz-templates:editor.versions.loading")}</p>;
    if (data.results.length === 0)
      return <p className="text-body-sm-regular text-secondary">{t("pz-templates:editor.versions.none")}</p>;
    return (
      <ul className="flex flex-col">
        {data.results.map((version) => (
          <li key={version.number} className="flex flex-wrap items-center gap-3 border-b border-subtle py-2">
            <div className="flex min-w-0 flex-1 flex-col">
              <span className="text-body-sm-medium text-primary">
                {t("pz-templates:version.number", { number: version.number })}
                {version.current && ` · ${t("pz-templates:editor.versions.current")}`}
              </span>
              <span className="text-body-xs-regular text-secondary">
                {t("pz-templates:editor.versions.published", {
                  date: renderFormattedDate(version.published_at) ?? "",
                  name: version.published_by?.display_name ?? t("pz-templates:left"),
                })}
              </span>
            </div>
            <Button
              variant="ghost"
              size="sm"
              stretch="auto"
              label={t("pz-templates:editor.read_version", { n: version.number })}
              onClick={() => setReading(reading === version.number ? null : version.number)}
            />
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-templates:editor.versions.restore")}
              loading={busy === version.number}
              disabled={busy !== null}
              onClick={() => void restore(version.number)}
            />
            {reading === version.number && (
              <div className="w-full">
                {readError ? (
                  <Button
                    variant="secondary"
                    size="sm"
                    stretch="auto"
                    label={t("common.retry")}
                    onClick={() => void retryRead()}
                  />
                ) : versionDoc?.payload ? (
                  <ol>
                    {itemsOf(versionDoc.payload).map((row) => (
                      <li className="py-1 text-body-sm-regular" key={row.n}>
                        {row.n} · <bdi>{row.title}</bdi>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p>{t("pz-templates:editor.versions.loading")}</p>
                )}
              </div>
            )}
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
              <DialogTitle>{t("pz-templates:editor.versions.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-3 pb-2">
              <p className="text-body-sm-regular text-secondary">{t("pz-templates:editor.versions.about")}</p>
              {body()}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("close")} onClick={onClose} />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}

/** The line in the header that says where the draft stands. */
function SaveLine({ draft }: { draft: TDraft }) {
  const { t } = useTranslation();
  const { template, state } = draft;
  if (state === "stale")
    return (
      <div className="flex flex-wrap items-center gap-2 text-body-sm-regular text-warning-primary" role="alert">
        <span>{t("pz-templates:editor.save.stale")}</span>
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("pz-templates:editor.save.load_theirs")}
          onClick={() => void draft.loadTheirs()}
        />
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("pz-templates:editor.save.keep_mine")}
          onClick={draft.keepMine}
        />
      </div>
    );
  if (state === "failed")
    return (
      <div className="flex flex-wrap items-center gap-2 text-body-sm-regular text-danger-primary" role="alert">
        <span>{t("pz-templates:editor.save.failed")}</span>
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
    if (state === "saving" || state === "changed") return t("pz-templates:editor.save.saving");
    if (template.has_draft) return t("pz-templates:editor.save.draft");
    if (template.version) return t("pz-templates:editor.save.published", { number: template.version.number });
    return t("pz-templates:editor.save.empty");
  };
  return (
    <p className="text-body-sm-regular text-secondary" aria-live="polite">
      {text()}
    </p>
  );
}

type TPanel = "variables" | "preview";

/** A template's own page: its work items as an outline, its variables, and publishing. */
export function TemplateEditor({ first }: { first: TTemplateDetail }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug = "" } = useParams();
  const draft = useDraft(first);
  const { template, doc, state } = draft;
  const [narrow, setNarrow] = useState(
    () => typeof window !== "undefined" && window.matchMedia("(max-width: 767px)").matches
  );
  useEffect(() => {
    const query = window.matchMedia("(max-width: 767px)");
    const resize = () => setNarrow(query.matches);
    query.addEventListener("change", resize);
    return () => query.removeEventListener("change", resize);
  }, []);
  const readOnly = !template.can.change || template.example || narrow;
  const [projectTab, setProjectTab] = useState<ProjectTab>("items");
  const [selected, setSelected] = useState<number | null>(null);
  const [initial, setInitial] = useState<string>();
  const item = itemsOf(doc).find((row) => row.n === selected);
  const blocker = useBlocker(state !== "saved");
  useEffect(() => {
    if (blocker.state !== "blocked") return;
    if (window.confirm(t("pz-templates:editor.leave"))) blocker.proceed();
    else blocker.reset();
  }, [blocker, t]);
  const chooseProjectTab = (next: ProjectTab) => {
    setProjectTab(next);
    setSelected(null);
  };
  const select = (n: number) => {
    setProjectTab("items");
    setSelected(n);
    requestAnimationFrame(() => document.getElementById("pz-template-panel")?.focus());
  };
  const closeItem = () => {
    setSelected(null);
    requestAnimationFrame(() => document.getElementById("pz-item-" + selected)?.focus());
  };
  const showVariable = (key: string) => {
    setSelected(null);
    setPanel("variables");
    setInitial(key);
    requestAnimationFrame(() =>
      document
        .getElementById("pz-variable-" + key)
        ?.querySelector("input")
        ?.focus()
    );
  };
  const onNew = () => {
    if (readOnly) return;
    const added = addVariable(doc, "text");
    draft.change(() => added.doc);
    showVariable(added.key);
  };
  const [sample, setSample] = useState<TRuleAsk["sample"]>();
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
      setToast({ type: "success", title: t("pz-templates:editor.publish.done", { number: version.number }) });
    } catch (refusal) {
      const { code, details } = refusal as TPzError;
      if (code === "template_has_problems") {
        const listed = (details.problems ?? []) as TProblem[];
        setFound(problemsBy(doc, listed));
        setToast({
          type: "error",
          title: t("pz-templates:editor.publish.to_correct", { count: listed.length }),
        });
      } else failed(t("pz-templates:editor.publish.failed"), refusal, t("pz-common:try_again"));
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
      failed(t("pz-templates:not_duplicated"), refusal, t("pz-common:try_again"));
    }
  };

  const canPublish = !readOnly && (template.has_draft || state !== "saved");

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3 border-b border-subtle pb-4">
        <div className="flex flex-wrap items-start gap-3">
          <div className="flex min-w-0 flex-1 basis-72 flex-col gap-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-h4-medium text-primary" dir="auto">
                {template.name.label || t("pz-templates:editor.unnamed")}
              </h1>
              <Badge variant="neutral" size="sm" label={t(`pz-templates:kind.${template.kind}`)} />
              {template.example && <Badge variant="neutral" size="sm" label={t("pz-templates:example")} />}
            </div>
            {template.description.label && (
              <p className="text-body-sm-regular text-secondary" dir="auto">
                {template.description.label}
              </p>
            )}
            {!readOnly && <SaveLine draft={draft} />}
            {readOnly && (
              <p className="text-body-sm-regular text-secondary">
                {t(narrow ? "pz-templates:editor.wider" : "pz-templates:editor.read_only")}
              </p>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {!readOnly && (
              <Button
                variant="ghost"
                size="md"
                stretch="auto"
                label={t("pz-templates:editor.details")}
                onClick={() => setAsking("details")}
              />
            )}
            {!readOnly && template.version && (
              <Button
                variant="ghost"
                size="md"
                stretch="auto"
                label={t("pz-templates:editor.versions.title")}
                onClick={() => setAsking("versions")}
              />
            )}
            {!template.can.change && template.version && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-templates:duplicate")}
                onClick={() => void duplicate()}
              />
            )}
            {template.can.share && !template.example && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-templates:share.action")}
                onClick={() => setAsking("share")}
              />
            )}
            {template.can.use && template.version && !template.hidden && template.kind !== "project" && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-templates:repeat.menu")}
                onClick={() => setAsking("repeat")}
              />
            )}
            {template.can.use && template.version && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-templates:use.action")}
                onClick={() => setAsking("use")}
              />
            )}
            {!readOnly && (
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-templates:editor.publish.action")}
                loading={busy}
                disabled={!canPublish || state === "stale"}
                onClick={() => setAsking("publish")}
              />
            )}
          </div>
        </div>
        {(found.items.size > 0 || found.variables.size > 0 || found.project.length > 0) && (
          <div role="alert" className="flex flex-col items-start gap-1 text-body-sm-medium text-danger-primary">
            {found.project.map(({ at, code, message }) => {
              const section = tabForProblem(at) ?? "settings";
              return (
                <button
                  key={at + code}
                  type="button"
                  className="text-start underline"
                  onClick={() => {
                    chooseProjectTab(section);
                    requestAnimationFrame(() => document.getElementById("pz-project-tab")?.focus());
                  }}
                >
                  {t("pz-templates:project_editor.tabs." + section)} · {message}
                </button>
              );
            })}
            {[...found.items].map(([n, messages]) => (
              <button type="button" className="text-start underline" key={n} onClick={() => select(n)}>
                {t("pz-templates:editor.item_number", { n })} · {messages.join(" ")}
              </button>
            ))}
            {[...found.variables].map(([key, messages]) => (
              <button type="button" className="text-start underline" key={key} onClick={() => showVariable(key)}>
                {key} · {messages.join(" ")}
              </button>
            ))}
          </div>
        )}
        {found.other.length > 0 && (
          <ul className="flex flex-col gap-0.5 text-body-sm-regular text-danger-primary" role="alert">
            {found.other.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        )}
      </header>
      <TemplateCatalog initial={template.kind === "project" ? null : template.source_project?.id}>
        <div className="@container">
          <div
            className={
              panel === "preview"
                ? "grid min-w-0 grid-cols-1 gap-8 @[900px]:grid-cols-[minmax(0,1fr)_min(46%,32rem)]"
                : "grid min-w-0 grid-cols-1 gap-8 @[900px]:grid-cols-[minmax(0,1fr)_22rem]"
            }
          >
            <div className="flex min-w-0 flex-col gap-3">
              {doc.kind === "cycle" && (
                <CycleHeader
                  key={doc.cycles?.[0]?.n}
                  doc={doc}
                  change={draft.change}
                  onNew={onNew}
                  readOnly={readOnly}
                  sample={panel === "preview" && !item ? sample : undefined}
                />
              )}
              <ProjectTabs
                doc={doc}
                tab={projectTab}
                onSelect={chooseProjectTab}
                change={draft.change}
                readOnly={readOnly}
                onNew={onNew}
                sample={panel === "preview" && !item ? sample : undefined}
              >
                <Outline
                  sample={panel === "preview" && !item ? sample : undefined}
                  select={select}
                  selected={selected}
                  onNew={onNew}
                  doc={doc}
                  change={draft.change}
                  readOnly={readOnly}
                  problems={found.items}
                />
              </ProjectTabs>
            </div>
            <aside className="flex min-w-0 flex-col gap-3">
              {template.kind !== "project" && (item || panel !== "preview") && <CatalogProject />}
              {item ? (
                <ItemPanel
                  key={item.n}
                  doc={doc}
                  item={item}
                  readOnly={readOnly}
                  change={draft.change}
                  onNew={onNew}
                  onClose={closeItem}
                />
              ) : (
                <>
                  <Tabs variant="underline" value={panel} onValueChange={(value) => setPanel(value as TPanel)}>
                    <TabsList aria-label={t("pz-templates:editor.side")}>
                      <Tab value="variables" label={t("pz-templates:editor.variables")} />
                      <Tab value="preview" label={t("pz-templates:editor.preview.title")} />
                    </TabsList>
                  </Tabs>
                  {panel === "variables" ? (
                    <VariablesPanel
                      key={initial}
                      initial={initial}
                      select={select}
                      doc={doc}
                      change={draft.change}
                      readOnly={readOnly}
                      problems={found.variables}
                    />
                  ) : (
                    <PreviewPanel
                      onSample={setSample}
                      template={template}
                      doc={doc}
                      revision={draft.revision()}
                      isSaved={state === "saved"}
                    />
                  )}
                </>
              )}
            </aside>
          </div>
        </div>
      </TemplateCatalog>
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
        title={t("pz-templates:editor.publish.title", { number: nextNumber })}
        content={t("pz-templates:editor.publish.text")}
        primaryButtonText={{
          default: t("pz-templates:editor.publish.action"),
          loading: t("pz-templates:editor.publish.publishing"),
        }}
        handleClose={() => !busy && setAsking(null)}
        handleSubmit={publish}
      />
    </div>
  );
}
