// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { ClipboardOutline, SearchOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { useAppRouter } from "@/hooks/use-app-router";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { useReason } from "@/projectzero/components/reason-dialog";
import { formService } from "./form.service";
import { FormCard } from "./library-card";
import { Examples, StartDialog } from "./start-dialog";
import type { TFormRow } from "./types";
import { useForms, useMakeForm, useRefusal, useReloadForms } from "./use-forms";

const GRID = "grid grid-cols-[repeat(auto-fill,minmax(min(100%,248px),1fr))] gap-4";
/** Fewer than this are seen at once, without a search. */
const MANY = 8;

const matches = (query: string) => (form: TFormRow) =>
  `${form.name} ${form.owner?.display_name ?? ""}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase());

export function FormsPage({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const [isStarting, setIsStarting] = useState(false);
  const title = t("pz-questionnaires:title");
  return (
    <>
      <PageHead title={title} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem className="min-w-0">
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink label={title} icon={<ClipboardOutline className="size-4 text-tertiary" />} isLast />
                  }
                  isLast
                />
              </Breadcrumbs>
            </Header.LeftItem>
            <Header.RightItem>
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-questionnaires:new")}
                onClick={() => setIsStarting(true)}
              />
            </Header.RightItem>
          </Header>
        }
      />
      <ContentWrapper>
        <Library workspaceSlug={workspaceSlug} />
      </ContentWrapper>
      {isStarting && <StartDialog workspaceSlug={workspaceSlug} onClose={() => setIsStarting(false)} />}
    </>
  );
}

function Library({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const { data, error, mutate } = useForms();
  const [query, setQuery] = useState("");
  if (error && !data) return <CouldNotLoad title={t("pz-questionnaires:list.not_loaded")} retry={() => mutate()} />;
  if (!data) return <Loading />;

  const { results, without_owner: left } = data;
  if (!results.length && !left.length) return <First workspaceSlug={workspaceSlug} />;
  const found = results.filter(matches(query));
  const groups = [
    { key: "mine", rows: found.filter(({ is_mine }) => is_mine) },
    { key: "shared", rows: found.filter(({ is_mine }) => !is_mine) },
  ].filter(({ rows }) => rows.length);
  const search = t("pz-questionnaires:list.search");
  return (
    <div className="flex flex-col gap-7 px-page-x py-5">
      {results.length >= MANY && (
        <label className="flex h-8 w-full items-center gap-2 rounded-md border border-subtle px-2 focus-within:border-accent-strong sm:w-64">
          <SearchOutline className="size-4 shrink-0 text-tertiary" />
          <input
            type="search"
            className="min-w-0 flex-1 bg-transparent text-body-sm-regular text-primary outline-none"
            placeholder={search}
            aria-label={search}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
      )}
      {results.length > 0 && !found.length && (
        <EmptyStateDetailed
          align="center"
          title={t("pz-questionnaires:list.no_match")}
          actions={[{ label: t("pz-questionnaires:list.clear"), onClick: () => setQuery("") }]}
        />
      )}
      {groups.map(({ key, rows }) => (
        <section key={key} className="flex flex-col gap-3">
          {(groups.length > 1 || key === "shared") && (
            <h2 className="text-body-sm-semibold text-primary">{t(`pz-questionnaires:list.${key}`)}</h2>
          )}
          <div className={GRID}>
            {rows.map((form) => (
              <FormCard key={form.id} form={form} workspaceSlug={workspaceSlug} />
            ))}
          </div>
        </section>
      ))}
      {left.length > 0 && <WithoutOwner forms={left} workspaceSlug={workspaceSlug} />}
    </div>
  );
}

/** What stands here before there is any form: what it is for, and the examples themselves. */
function First({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const make = useMakeForm(workspaceSlug);
  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-page-x py-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex max-w-xl flex-col gap-1">
          <h2 className="text-h4-semibold text-primary">{t("pz-questionnaires:first.title")}</h2>
          <p className="text-body-md-regular text-secondary">{t("pz-questionnaires:first.text")}</p>
        </div>
        <Button
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t("pz-questionnaires:start.empty")}
          loading={make.busy === "empty"}
          disabled={!!make.busy && make.busy !== "empty"}
          onClick={() => void make.startEmpty()}
        />
      </div>
      <Examples make={make} />
    </div>
  );
}

type TLeft = { id: string; name: string }[];

/** Forms of people who have left. Whoever leads the organization can take them, and says why. */
function WithoutOwner({ forms, workspaceSlug }: { forms: TLeft; workspaceSlug: string }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const reload = useReloadForms();
  const refuse = useRefusal();
  const { withReason, reasonDialog } = useReason();
  const take = async (id: string) => {
    try {
      const taken = await withReason((reason) => formService.change(id, { owner: "me", reason }));
      if (!taken) return;
      reload();
      router.push(`/${workspaceSlug}/forms/${id}/?tab=answers`);
    } catch (error) {
      refuse(error);
    }
  };
  return (
    <section className="flex flex-col gap-3">
      <div>
        <h2 className="text-body-sm-semibold text-primary">{t("pz-questionnaires:left.title")}</h2>
        <p className="text-body-xs-regular text-secondary">{t("pz-questionnaires:left.text")}</p>
      </div>
      <ul className="divide-y divide-subtle rounded-lg border border-subtle bg-surface-1">
        {forms.map(({ id, name }) => (
          <li key={id} className="flex items-center justify-between gap-3 px-3 py-2">
            <bdi className="min-w-0 truncate text-body-sm-regular text-primary">
              {name || t("pz-questionnaires:untitled")}
            </bdi>
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-questionnaires:left.take")}
              onClick={() => void take(id)}
            />
          </li>
        ))}
      </ul>
      {reasonDialog}
    </section>
  );
}

const Loading = () => (
  <div className={`${GRID} animate-pulse px-page-x py-5 motion-reduce:animate-none`}>
    {Array.from({ length: 8 }, (_, at) => (
      // oxlint-disable-next-line react/no-array-index-key -- frames without data
      <div key={at} className="overflow-hidden rounded-lg border border-subtle bg-surface-1">
        <div className="aspect-[240/132] bg-layer-3" />
        <div className="flex flex-col gap-2 p-3">
          <div className="h-3 w-1/2 rounded-sm bg-layer-3" />
          <div className="h-3 w-4/5 rounded-sm bg-layer-3" />
        </div>
      </div>
    ))}
  </div>
);
