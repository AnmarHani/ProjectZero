// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import useSize from "@/hooks/use-window-size";
import { FillBar } from "@/projectzero/ai/fill-bar";
import { FillMarks } from "@/projectzero/ai/fill-marks";
import { useFill } from "@/projectzero/ai/use-fill";
import { DepartmentPage } from "@/projectzero/components/departments/page";
import { IconField } from "@/projectzero/components/icon-field";
import { NotFound } from "@/projectzero/components/not-found";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { useAccess } from "@/projectzero/store/use-access";
import type { TProblem, TRequestType } from "../types";
import { LanguageSwitch } from "./language-switch";
import { PreviewDialog } from "./preview-dialog";
import { PublishDialog } from "./publish-dialog";
import { typeFillPairs, withTypeFilled } from "./fill-texts";
import { BUILDER_TABS } from "./tabs";
import { textsInput } from "./texts-input";
import type { TBuilderLanguage } from "./texts-input";
import { useTypeDraft } from "./use-type-draft";

type Props = { workspaceSlug: string; code: string; typeId: string };

/** "Draft" until the first version, then "Draft of version 5" while 4 is the published one. */
const useStateText = () => {
  const { t } = useTranslation();
  return ({ state, version, unpublished_changes }: TRequestType) => {
    if (version === null) return t("pz-request-types:state.draft");
    if (state === "published" && !unpublished_changes) return t("pz-request-types:state.published", { version });
    if (state === "retired" && !unpublished_changes) return t("pz-request-types:state.retired");
    return t("pz-request-types:state.next_draft", { version: version + 1 });
  };
};

/** One request type: its name and icon, and a tab for each thing a manager decides about it. */
export function RequestTypeBuilder({ workspaceSlug, code, typeId }: Props) {
  const { t, currentLocale } = useTranslation();
  const stateText = useStateText();
  const [width] = useSize();
  const { type, loadError, reload, change, propose, reviewing, finishReview, saveNow, run, saveState, error } =
    useTypeDraft(typeId);
  const { me } = useAccess();
  // The person's own language arrives a moment after the page.
  const [chosen, setLanguage] = useState<TBuilderLanguage>();
  const language = chosen ?? (currentLocale === "ar" ? "ar" : "en");
  const askedTab = useSearchParams().get("tab");
  const [tab, setTab] = useState(
    askedTab && BUILDER_TABS.some(({ key }) => key === askedTab) ? askedTab : BUILDER_TABS[0].key
  );
  const [dialog, setDialog] = useState<"preview" | "publish" | null>(null);
  const [notPublished, setNotPublished] = useState<TProblem[]>([]);
  // Proposals on all tabs share one review, including texts in the other language.
  const fill = useFill(type ? typeFillPairs(type) : [], (key, side, text) =>
    propose((now) => withTypeFilled(now, key, side, text))
  );

  if (!type && loadError && ["not_found", "forbidden"].includes(loadError.code)) return <NotFound />;
  // An address that names another department than the one the type belongs to.
  if (type && me?.departments.every(({ id, code: other }) => other !== code || id !== type.department_id))
    return <NotFound />;

  const readOnly = width < 768;
  const { Component } = BUILDER_TABS.find(({ key }) => key === tab) ?? BUILDER_TABS[0];
  const name = type && inLanguage(type.name, language);
  const refused = error?.code === "invalid_draft" ? (error.details.problems as TProblem[]) : [];
  const canPublish = type && (type.state !== "published" || type.unpublished_changes);

  const body = () => {
    if (!type && loadError)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-request-types:could_not_load_one")}
          description={loadError.message}
          rootClassName="py-20"
          actions={[{ label: t("common.retry"), onClick: () => void reload(), variant: "secondary" }]}
        />
      );
    if (!type)
      return (
        <Loader className="flex flex-1 gap-6">
          <Loader.Item width="176px" height="260px" />
          <Loader.Item width="100%" height="260px" />
          <Loader.Item width="320px" height="260px" />
        </Loader>
      );
    return (
      <>
        <PageHead title={name} />
        <div className="flex flex-wrap items-end gap-3">
          <IconField label={t("pz-request-types:icon")} value={type.icon} onChange={(icon) => change({ icon })} />
          <div className="max-w-md min-w-40 flex-1">
            <InputField
              {...textsInput(type.name, language, ({ en, ar }) => change({ name: { en, ar } }))}
              type="text"
              size="lg"
              orientation="vertical"
              label={t("name")}
              hint={fill.isProposed("name", language) ? t("pz-ai:fill.proposed") : undefined}
              disabled={readOnly}
            />
          </div>
          <div className="flex h-(--control-height-lg) items-center">
            <Badge size="sm" variant={type.unpublished_changes ? "warning" : "neutral"} label={stateText(type)} />
          </div>
          <div className="ms-auto">
            <LanguageSwitch value={language} onChange={setLanguage} />
          </div>
        </div>
        {(!readOnly || reviewing) && (
          <FillBar
            fill={fill}
            onReview={
              reviewing
                ? (keep) => {
                    if (keep) fill.forget();
                    else fill.undo();
                    finishReview(keep);
                  }
                : undefined
            }
          />
        )}
        {BUILDER_TABS.length > 1 && (
          <Tabs variant="underline" value={tab} onValueChange={setTab}>
            <TabsList aria-label={name}>
              {BUILDER_TABS.map(({ key }) => (
                <Tab key={key} value={key} label={t(`pz-request-types:tab.${key}`)} />
              ))}
            </TabsList>
          </Tabs>
        )}
        <FillMarks.Provider value={fill.isProposed}>
          <Component
            type={type}
            change={(values) => {
              setNotPublished([]);
              change(values);
            }}
            run={run}
            language={language}
            problems={[...refused, ...notPublished]}
            openTab={setTab}
            readOnly={readOnly}
          />
        </FillMarks.Provider>
        {dialog === "preview" && <PreviewDialog type={type} language={language} onClose={() => setDialog(null)} />}
        {dialog === "publish" && (
          <PublishDialog
            type={type}
            run={run}
            problems={notPublished}
            onProblems={setNotPublished}
            openTab={setTab}
            onClose={() => setDialog(null)}
          />
        )}
      </>
    );
  };

  return (
    <DepartmentPage
      code={code}
      path={[
        { label: t("pz-request-types:title"), href: `/${workspaceSlug}/departments/${code}/request-types` },
        ...(name ? [{ label: name }] : []),
      ]}
      actions={() =>
        type && (
          <>
            <div role="status" className="flex items-center gap-2 text-body-xs-regular text-tertiary">
              {reviewing ? (
                t("pz-ai:fill.paused")
              ) : saveState === "failed" ? (
                <>
                  <span className="text-danger-primary">{error?.message || t("pz-request-types:save.failed")}</span>
                  <Button
                    variant="secondary"
                    size="md"
                    stretch="auto"
                    label={t("pz-request-types:save.again")}
                    onClick={() => void saveNow()}
                  />
                </>
              ) : (
                saveState && t(`pz-request-types:save.${saveState}`)
              )}
            </div>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-request-types:preview.open")}
              onClick={() => setDialog("preview")}
            />
            {!readOnly && (
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t(`pz-request-types:publish.${type.state === "retired" ? "again" : "button"}`)}
                disabled={!canPublish || reviewing || fill.isBusy}
                onClick={() => setDialog("publish")}
              />
            )}
          </>
        )
      }
    >
      {() => <div className="flex min-h-full flex-col gap-5 p-page-x">{body()}</div>}
    </DepartmentPage>
  );
}
