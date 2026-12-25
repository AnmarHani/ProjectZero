// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ArrowNarrowLeftOutline, CloseOutline, MenuOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { PageHead } from "@/components/core/page-title";
import { useAppRouter } from "@/hooks/use-app-router";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { useSettingsPages } from "@/projectzero/settings/pages";
import { useAccess } from "@/projectzero/store/use-access";
import { useTokenRules } from "@/projectzero/tokens/use-tokens";
import { partsOf } from "./guide";
import { GuidePage } from "./guide-page";
import { aboutOf, summaryOf } from "./model";
import { OperationList, plainName } from "./operation-list";
import { OperationPage } from "./operation-page";
import type { TKept } from "./operation-page";
import { ReferenceContext, serverHere, useLoadedReference } from "./reference";
import type { TLanguage } from "./types";

/** Whoever may make a token may read what can be done with it. */
function useMayRead() {
  const { data: rules, error } = useTokenRules();
  const { can, isLoading } = useAccess();
  if ((!rules && !error) || isLoading) return undefined;
  return rules?.personal_tokens !== false || can("org.service_accounts.manage");
}

/** The guide names a server that is nobody's. Here it is this one. */
const here = (guide: string) =>
  guide.replaceAll("https://<your ProjectZero>", serverHere()).replaceAll("https://projects.example.com", serverHere());

const Waiting = () => (
  <Loader className="mx-auto flex w-full max-w-190 flex-col gap-4 px-page-x py-9 lg:px-12">
    <Loader.Item height="32px" width="60%" />
    <Loader.Item height="48px" width="100%" />
    <Loader.Item height="220px" width="100%" />
    <Loader.Item height="220px" width="100%" />
  </Loader>
);

/** Every address for programs, to read, to try and to copy. The list takes the place of the settings menu. */
export const ApiReference = observer(function ApiReference({ operationId }: { operationId?: string }) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams();
  const router = useAppRouter();
  const { canOpen } = useSettingsPages(workspaceSlug);
  const mayRead = useMayRead();
  const { reference, error, retry } = useLoadedReference(!!mayRead);
  const language: TLanguage = currentLocale === "ar" ? "ar" : "en";
  const guide = useMemo(
    () => partsOf(here((reference && aboutOf(reference.info, language)) ?? "")),
    [reference, language]
  );
  const hrefOf = useCallback(
    (id?: string) => `/${workspaceSlug}/settings/api-reference/${id ? `${id}/` : ""}`,
    [workspaceSlug]
  );
  const shown = useMemo(() => reference && { reference, language, hrefOf }, [reference, language, hrefOf]);
  // A token that was pasted lives here and nowhere else.
  const [kept, setKept] = useState<TKept>({ token: "", ids: {}, code: "curl" });
  const [isListOpen, setIsListOpen] = useState(false);
  const content = useRef<HTMLDivElement>(null);

  const operation = reference?.operations.find(({ id }) => id === operationId);
  const back = canOpen(WORKSPACE_SETTINGS.api) ? `/${workspaceSlug}/settings/api/` : "/settings/profile/api-tokens/";

  useEffect(() => {
    if (!window.location.hash) content.current?.scrollTo({ top: 0 });
  }, [operationId]);

  /** On a phone the list goes away with the row that had the focus. */
  const close = () => {
    if (!isListOpen) return;
    setIsListOpen(false);
    requestAnimationFrame(() => content.current?.focus({ preventScroll: true }));
  };

  const head = <PageHead title={operation ? plainName(summaryOf(operation, language)) : t("pz-api-reference:title")} />;
  const top = (
    <div className="flex shrink-0 items-center gap-2 px-4 py-3 text-body-md-medium">
      <IconButton
        variant="tertiary"
        size="sm"
        icon={
          <Icon
            icon={<ArrowNarrowLeftOutline className="pz-mirror-inline" aria-hidden focusable={false} />}
            size="sm"
          />
        }
        aria-label={t("pz-api-reference:back")}
        onClick={() => router.push(back)}
      />
      <p className="min-w-0 flex-1 truncate">{t("pz-api-reference:title")}</p>
      {reference && (
        <div className="md:hidden">
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            icon={<Icon icon={isListOpen ? CloseOutline : MenuOutline} />}
            label={t(isListOpen ? "pz-api-reference:list.close" : "pz-api-reference:list.open")}
            aria-expanded={isListOpen}
            onClick={() => setIsListOpen(!isListOpen)}
          />
        </div>
      )}
    </div>
  );

  if (mayRead === false)
    return (
      <div className="flex size-full flex-col">
        {head}
        {top}
        <EmptyStateDetailed
          align="center"
          assetKey="no-access"
          title={t("pz-api-reference:closed.title")}
          description={t("pz-api-reference:closed.about")}
        />
      </div>
    );

  const body = () => {
    if (error && !reference) return <CouldNotLoad title={t("pz-api-reference:could_not_load")} retry={retry} />;
    if (!reference) return <Waiting />;
    if (!operationId) return <GuidePage parts={guide} />;
    if (operation)
      return (
        <OperationPage
          key={operation.id}
          operation={operation}
          kept={kept}
          onKeep={(more) => setKept((before) => ({ ...before, ...more }))}
        />
      );
    return (
      <EmptyStateDetailed
        align="center"
        assetKey="error-404"
        assetClassName="size-40"
        title={t("pz-api-reference:unknown.title")}
        description={t("pz-api-reference:unknown.about")}
        customButton={
          <Button
            variant="primary"
            size="lg"
            stretch="auto"
            label={t("pz-api-reference:unknown.guide")}
            nativeButton={false}
            render={<Link href={hrefOf()} />}
          />
        }
      />
    );
  };

  const page = (
    <div className="flex size-full min-h-0 flex-col md:flex-row">
      {head}
      <div
        className={cn(
          "flex shrink-0 flex-col border-subtle bg-surface-1 max-md:border-b md:h-full md:w-80 md:border-e",
          isListOpen && "max-md:min-h-0 max-md:flex-1"
        )}
      >
        {top}
        <div className={cn("min-h-0 flex-1 flex-col md:flex", isListOpen ? "flex" : "hidden")}>
          {reference ? (
            <OperationList currentId={operationId} guide={guide} onOpen={close} />
          ) : (
            !error && (
              <Loader className="flex flex-col gap-2 px-4">
                {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
                  <Loader.Item key={n} height="32px" />
                ))}
              </Loader>
            )
          )}
        </div>
      </div>
      <div
        ref={content}
        tabIndex={-1}
        className={cn(
          "vertical-scrollbar @container scrollbar-md min-h-0 min-w-0 flex-1 overflow-y-auto outline-none",
          {
            "max-md:hidden": isListOpen,
          }
        )}
      >
        {body()}
      </div>
    </div>
  );

  return shown ? <ReferenceContext.Provider value={shown}>{page}</ReferenceContext.Provider> : page;
});
