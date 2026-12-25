// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSearchParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from "@makeplane/propel/components/menu";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import {
  ClipboardOutline,
  CopyOutline,
  DeleteOutline,
  PlayOutline,
  MoreHorizontalOutline,
  RedoOutline,
  UndoOutline,
} from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { useAppRouter } from "@/hooks/use-app-router";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { AnswersTab } from "./answers/answers-tab";
import { withoutEmpty } from "./edit";
import { Editor } from "./editor/editor";
import { shownProblems } from "./editor/problems";
import type { TRefused } from "./editor/problems";
import { formService } from "./form.service";
import { DeleteForm, Phase } from "./library-card";
import { ShareTab } from "./share/share-tab";
import { Trial } from "./trial";
import type { TForm, TProblem } from "./types";
import { useDraft } from "./use-draft";
import type { TDraft } from "./use-draft";
import { useForm, useMakeForm, useRefusal, useReloadForms } from "./use-forms";

const TABS = ["questions", "share", "answers"] as const;
type TTab = (typeof TABS)[number];

export function FormPage({ workspaceSlug, formId }: { workspaceSlug: string; formId: string }) {
  const { t } = useTranslation();
  const { data: form, error, mutate } = useForm(formId);
  // Another version of somebody else begins from the start, with nothing to undo.
  const [round, setRound] = useState(0);

  if (error?.code === "not_found") return <NotFound />;
  if (form)
    return (
      <Loaded
        key={`${form.id}.${round}`}
        workspaceSlug={workspaceSlug}
        form={form}
        keep={(next) => void mutate(next, { revalidate: false })}
        reload={async () => {
          await mutate();
          setRound((count) => count + 1);
        }}
      />
    );
  return (
    <>
      <PageHead title={t("pz-questionnaires:title")} />
      <AppHeader header={<Header>{null}</Header>} />
      <ContentWrapper>
        {error ? (
          <CouldNotLoad title={t("pz-questionnaires:form_not_loaded")} retry={mutate} />
        ) : (
          <Loader className="mx-auto flex w-full max-w-2xl flex-col gap-6 px-page-x py-8">
            <Loader.Item height="160px" width="100%" />
            <Loader.Item height="96px" width="100%" />
            <Loader.Item height="96px" width="100%" />
          </Loader>
        )}
      </ContentWrapper>
    </>
  );
}

type TLoaded = {
  workspaceSlug: string;
  form: TForm;
  keep: (form: TForm) => void;
  reload: () => Promise<void>;
};

function Loaded({ workspaceSlug, form, keep, reload }: TLoaded) {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const reloadList = useReloadForms();
  const [params, setParams] = useSearchParams();
  const wanted = TABS.find((key) => key === params.get("tab")) ?? "questions";
  // Whoever only reads the answers finds nothing else here.
  const tab: TTab = form.can_edit ? wanted : "answers";
  const setTab = (next: TTab) =>
    setParams((before) => {
      const kept = new URLSearchParams(before);
      if (next === "questions") kept.delete("tab");
      else kept.set("tab", next);
      return kept;
    });

  const draft = useDraft(form, (saved) => {
    keep({ ...form, ...saved, name: saved.draft.title });
    reloadList();
  });
  const [isTrying, setIsTrying] = useState(false);
  const [isPublishing, setIsPublishing] = useState(false);
  const [refused, setRefused] = useState<TRefused | null>(null);
  const problems = shownProblems(refused, draft.value, (code) => t(`pz-questionnaires:problem.${code}`));
  const isNew = form.state === "draft";

  const publish = async () => {
    setIsPublishing(true);
    const asked = withoutEmpty(draft.value);
    draft.change(() => asked);
    try {
      if (await draft.save()) {
        const published = await formService.publish(form.id);
        keep(published);
        reloadList();
        setRefused(null);
        setToast({ type: "success", title: t(`pz-questionnaires:${isNew ? "published" : "changes_published"}`) });
        if (isNew) setTab("share");
      }
    } catch (error) {
      const { code, details } = error as TPzError;
      if (code === "not_ready") {
        const found = details.problems as TProblem[];
        setRefused({ problems: found, draft: asked });
        setIsTrying(false);
        setTab("questions");
        const first = found.find(({ item }) => item)?.item;
        requestAnimationFrame(() =>
          document
            .querySelector(first ? `[data-item="${first}"]` : "[data-form-title]")
            ?.scrollIntoView({ block: "center", behavior: "smooth" })
        );
        setToast({ type: "error", title: t("pz-questionnaires:not_ready", { count: found.length }) });
      } else refuse(error);
    }
    setIsPublishing(false);
  };

  return (
    <>
      <PageHead title={draft.value.title || t("pz-questionnaires:untitled")} />
      <AppHeader
        header={
          <FormHeader
            workspaceSlug={workspaceSlug}
            form={form}
            draft={draft}
            isEditing={tab === "questions" && !isTrying}
            isTrying={isTrying}
            onTry={() => {
              setTab("questions");
              setIsTrying(true);
            }}
            isPublishing={isPublishing}
            onPublish={() => void publish()}
          />
        }
      />
      <div className="flex size-full flex-col overflow-hidden">
        {form.can_edit && (
          <div className="flex shrink-0 items-center gap-3 overflow-x-auto border-b border-subtle px-page-x">
            <Tabs
              variant="underline"
              value={tab}
              onValueChange={(key) => {
                setIsTrying(false);
                setTab(key as TTab);
              }}
            >
              <TabsList aria-label={t("pz-questionnaires:tabs.label")}>
                {TABS.map((key) => (
                  <Tab
                    key={key}
                    value={key}
                    label={
                      key === "answers" && form.answers
                        ? t("pz-questionnaires:tabs.answers_count", { count: form.answers })
                        : t(`pz-questionnaires:tabs.${key}`)
                    }
                  />
                ))}
              </TabsList>
            </Tabs>
          </div>
        )}
        {draft.state === "conflict" && (
          <Banner
            text={t("pz-questionnaires:conflict")}
            action={t("pz-questionnaires:conflict_load")}
            onAction={() => void reload()}
          />
        )}
        {draft.state === "failed" && (
          <Banner
            text={t("pz-questionnaires:not_saved")}
            action={t("pz-questionnaires:retry")}
            onAction={() => void draft.save()}
          />
        )}
        {tab === "questions" ? (
          <div className="min-h-0 flex-1">
            {isTrying ? (
              <Trial form={form} draft={draft.value} onClose={() => setIsTrying(false)} />
            ) : (
              <Editor formId={form.id} draft={draft} look={form.look} problems={problems} />
            )}
          </div>
        ) : (
          <ContentWrapper className="bg-layer-1">
            {tab === "share" ? (
              <ShareTab
                form={form}
                onChanged={(next) => {
                  keep(next);
                  reloadList();
                }}
                isPublishing={isPublishing}
                onPublish={() => void publish()}
              />
            ) : (
              <AnswersTab
                form={form}
                onChange={keep}
                onCount={(answers) => answers !== form.answers && keep({ ...form, answers })}
              />
            )}
          </ContentWrapper>
        )}
      </div>
    </>
  );
}

const Banner = ({ text, action, onAction }: { text: string; action: string; onAction: () => void }) => (
  <div
    role="alert"
    className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-danger-subtle bg-danger-subtle px-page-x py-2 text-body-sm-regular text-primary"
  >
    {text}
    <Button variant="secondary" size="sm" stretch="auto" label={action} onClick={onAction} />
  </div>
);

type THeader = {
  workspaceSlug: string;
  form: TForm;
  draft: TDraft;
  isEditing: boolean;
  isTrying: boolean;
  onTry: () => void;
  isPublishing: boolean;
  onPublish: () => void;
};

function FormHeader(props: THeader) {
  const { workspaceSlug, form, draft, isEditing, isTrying, onTry, isPublishing, onPublish } = props;
  const { t } = useTranslation();
  const router = useAppRouter();
  const reloadList = useReloadForms();
  const { copy, busy } = useMakeForm(workspaceSlug);
  const [isDeleting, setIsDeleting] = useState(false);
  const listHref = `/${workspaceSlug}/forms/`;
  const isNew = form.state === "draft";
  const hasChanges = isNew || form.is_changed || draft.state === "saving";
  const steps = [
    { key: "undo", icon: UndoOutline, run: draft.undo },
    { key: "redo", icon: RedoOutline, run: draft.redo },
  ];
  return (
    <>
      <Header>
        <Header.LeftItem className="min-w-0 overflow-hidden">
          <Breadcrumbs>
            <Breadcrumbs.Item
              component={
                <BreadcrumbLink
                  label={t("pz-questionnaires:title")}
                  href={listHref}
                  icon={<ClipboardOutline className="size-4 text-tertiary" />}
                />
              }
            />
            <Breadcrumbs.Item
              component={<BreadcrumbLink label={draft.value.title || t("pz-questionnaires:untitled")} isLast />}
              isLast
            />
          </Breadcrumbs>
          <span className="ms-2 hidden md:block">
            <Phase phase={form.state} />
          </span>
        </Header.LeftItem>
        <Header.RightItem className="shrink-0">
          {form.can_edit && (
            <>
              <span role="status" className="hidden text-body-xs-regular text-tertiary lg:block">
                {isEditing && (draft.state === "saving" || draft.state === "saved") && draft.undo
                  ? t(`pz-questionnaires:save_state.${draft.state}`)
                  : ""}
              </span>
              {isEditing &&
                steps.map(({ key, icon, run }) => (
                  <span key={key} className="hidden sm:block">
                    <IconButton
                      variant="ghost"
                      size="md"
                      disabled={!run}
                      aria-label={t(`pz-questionnaires:keys.${key}`)}
                      title={t(`pz-questionnaires:keys.${key}`)}
                      icon={<Icon icon={icon} />}
                      onClick={run}
                    />
                  </span>
                ))}
              {!isTrying && (
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  icon={<Icon icon={PlayOutline} />}
                  label={t("pz-questionnaires:trial.open")}
                  onClick={onTry}
                />
              )}
              {hasChanges && (
                <Button
                  variant="primary"
                  size="md"
                  stretch="auto"
                  label={t(isNew ? "pz-questionnaires:publish" : "pz-questionnaires:publish_changes")}
                  loading={isPublishing}
                  onClick={onPublish}
                />
              )}
            </>
          )}
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="secondary"
                  size="md"
                  aria-label={t("pz-questionnaires:list.more", { name: form.name })}
                  icon={<Icon icon={MoreHorizontalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              <MenuItem
                icon={<Icon icon={CopyOutline} />}
                label={t("pz-questionnaires:list.copy")}
                disabled={!!busy}
                onClick={() => void draft.save().then(() => copy(form.id))}
              />
              {form.is_mine && (
                <>
                  <MenuSeparator />
                  <MenuItem
                    variant="danger"
                    icon={<Icon icon={DeleteOutline} />}
                    label={t("pz-questionnaires:delete.action")}
                    onClick={() => setIsDeleting(true)}
                  />
                </>
              )}
            </MenuContent>
          </Menu>
        </Header.RightItem>
      </Header>
      {isDeleting && (
        <DeleteForm
          form={form}
          onGone={() => {
            reloadList();
            router.push(listHref);
          }}
          onClose={() => setIsDeleting(false)}
        />
      )}
    </>
  );
}
