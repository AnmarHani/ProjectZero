// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { Button } from "@makeplane/propel/components/button";
import { HelpOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import { DRAWINGS } from "@/projectzero/pictures/drawings";
import type { TDrawing } from "@/projectzero/pictures/drawings";
import { Picture } from "@/projectzero/pictures/picture";
import type { THelpGroup, THelpLink } from "@/projectzero/services/help.service";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { HelpArticle } from "./article";
import { HelpSearch } from "./search-box";
import { useHelpGroups } from "./use-help";

/** What stands above the articles of a group. */
const PICTURES: Record<string, TDrawing> = {
  start: "search",
  work: "board",
  requests: "route",
  forms: "form",
  docs: "doc",
  dashboards: "charts",
  automations: "rule",
  time: "month",
  assistant: "answer",
  account: "people",
  setting_up: "settings",
  people: "people",
  departments: "route",
  mail: "mail",
  ai: "answer",
  server: "copies",
  security: "key",
};
/** A long group shows this many, and the rest when asked. */
const FIRST = 6;

function Frame({ slug, title, children }: { slug: string; title?: string; children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <>
      <PageHead title={title ?? t("pz-help:title")} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={t("pz-help:title")}
                      href={title && `/${slug}/help/`}
                      icon={<HelpOutline className="size-4 text-tertiary" />}
                      isLast={!title}
                    />
                  }
                />
                {title && <Breadcrumbs.Item component={<BreadcrumbLink label={title} isLast />} />}
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <div className="assistant-room vertical-scrollbar scrollbar-md size-full overflow-y-auto">{children}</div>
    </>
  );
}

const linkIn = (slug: string) => (link: THelpLink, className: string) => (
  <Link href={`/${slug}/help/${link.key}/`} className={className}>
    {link.title}
  </Link>
);

/** Every article that the person may read, in groups. */
export const HelpCenter = observer(function HelpCenter({ slug }: { slug: string }) {
  const { t } = useTranslation();
  const { product_name } = useBrand();
  const { help } = useProjectZero();
  const { data: groups, error, mutate } = useHelpGroups();
  const [typed, setTyped] = useState("");
  const renderLink = linkIn(slug);

  const everyone = groups?.filter((group) => !group.is_for_admins) ?? [];
  const admins = groups?.filter((group) => group.is_for_admins) ?? [];
  return (
    <Frame slug={slug}>
      <div className="bg-accent-subtle px-6 py-10">
        <div className="mx-auto flex w-full max-w-2xl flex-col gap-4">
          <h1 className="text-center text-h3-semibold text-primary">
            {t("pz-help:question", { product: product_name })}
          </h1>
          <div className="flex flex-col gap-4 rounded-lg bg-surface-1 p-2 empty:hidden">
            <HelpSearch typed={typed} onType={setTyped} renderLink={renderLink}>
              {null}
            </HelpSearch>
          </div>
          <div className="flex flex-wrap justify-center gap-2">
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-help:tour")}
              nativeButton={false}
              render={<Link href={`/${slug}/welcome/`} />}
            />
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-help:contact")}
              onClick={() => help.open("contact")}
            />
          </div>
        </div>
      </div>
      <div className="mx-auto flex w-full max-w-5xl flex-col gap-12 px-6 py-10">
        {error && !groups ? (
          <CouldNotLoad title={t("pz-help:could_not_load")} retry={mutate} />
        ) : !groups ? (
          <Loader className="grid gap-8 md:grid-cols-2 xl:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <Loader.Item key={n} height="280px" width="100%" />
            ))}
          </Loader>
        ) : (
          <>
            <Groups groups={everyone} slug={slug} />
            {admins.length > 0 && (
              <section className="flex flex-col gap-6 border-t border-subtle pt-10">
                <div className="flex flex-col gap-1">
                  <h2 className="text-h4-semibold text-primary">{t("pz-help:for_admins")}</h2>
                  <p className="text-body-sm-regular text-secondary">{t("pz-help:for_admins_about")}</p>
                </div>
                <Groups groups={admins} slug={slug} />
              </section>
            )}
          </>
        )}
      </div>
    </Frame>
  );
});

function Groups({ groups, slug }: { groups: THelpGroup[]; slug: string }) {
  return (
    <div className="grid gap-x-8 gap-y-10 md:grid-cols-2 xl:grid-cols-3">
      {groups.map((group) => (
        <Group key={group.key} group={group} slug={slug} />
      ))}
    </div>
  );
}

function Group({ group: { key, title, articles }, slug }: { group: THelpGroup; slug: string }) {
  const { t } = useTranslation();
  const [isWhole, setIsWhole] = useState(false);
  const picture = PICTURES[key] ?? "search";
  const shown = isWhole ? articles : articles.slice(0, FIRST);
  return (
    <section aria-labelledby={`help-${key}`} className="flex min-w-0 flex-col gap-3">
      <Picture label={t(`pz-help:drawings.${picture}`)}>{DRAWINGS[picture]()}</Picture>
      <h3 id={`help-${key}`} className="text-body-md-semibold text-primary">
        {title}
      </h3>
      <ul className="-mx-2 flex flex-col">
        {shown.map((link) => (
          <li key={link.key}>
            {linkIn(slug)(
              link,
              "block rounded-md px-2 py-1.5 text-body-sm-regular text-secondary hover:bg-layer-1 hover:text-accent-primary"
            )}
          </li>
        ))}
      </ul>
      {articles.length > shown.length && (
        <button
          type="button"
          className="-mx-2 -mt-2 cursor-pointer self-start rounded-md px-2 py-1.5 text-body-sm-medium text-accent-primary outline-none hover:bg-layer-1 focus-visible:ring-2 focus-visible:ring-accent-strong"
          onClick={() => setIsWhole(true)}
        >
          {t("pz-help:more", { count: articles.length - shown.length })}
        </button>
      )}
    </section>
  );
}

/** One article as a page, with an address that can be sent to somebody. */
export const HelpArticlePage = observer(function HelpArticlePage({ slug, article }: { slug: string; article: string }) {
  const { data: groups } = useHelpGroups();
  const title = groups?.flatMap(({ articles }) => articles).find(({ key }) => key === article)?.title;
  if (groups && !title) return <NotFound />;
  return (
    <Frame slug={slug} title={title ?? "…"}>
      <div className="mx-auto w-full max-w-2xl px-6 py-10">
        <HelpArticle key={article} articleKey={article} renderLink={linkIn(slug)} whenMissing={<NotFound />} />
      </div>
    </Frame>
  );
});
