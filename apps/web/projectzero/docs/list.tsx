/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { DirectoryPagination } from "@/projectzero/components/directory-controls";
import { LockOutline, PagesOutline, StarFilled } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { ListItem, ListLayout } from "@/components/core/list";
import { ViewListLoader } from "@/components/ui/loader/view-list-loader";
import { useUser } from "@/hooks/store/user";
import useDebounce from "@/hooks/use-debounce";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { dayText, dateAndTime } from "@/projectzero/i18n/dates";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { docHref } from "./directory";
import type { TDocQuery } from "./directory";
import { docsService } from "./service";
import type { TDocPage, TDocRow } from "./service";

function DocRow({ doc, workspaceSlug }: { doc: TDocRow; workspaceSlug: string }) {
  const { t, currentLocale } = useTranslation();
  const { isMobile } = usePlatformOS();
  const parentRef = useRef<HTMLDivElement>(null);
  const owner = doc.is_mine
    ? t("pz-docs:owned_by_you")
    : doc.owner_label
      ? t("pz-docs:owner", { name: isolated(doc.owner_label) })
      : null;
  return (
    <ListItem
      parentRef={parentRef}
      isMobile={isMobile}
      title={doc.name?.trim() || t("pz-department-home:pins.untitled")}
      itemLink={docHref(workspaceSlug, doc)}
      prependTitleElement={<PagesOutline className="size-4 text-tertiary" />}
      appendTitleElement={
        (doc.is_private || doc.is_favorite || doc.has_audience) && (
          <span className="flex items-center gap-1.5">
            {doc.is_private && (
              <span role="img" aria-label={t("pz-docs:private")} title={t("pz-docs:private")}>
                <LockOutline className="size-3.5 text-tertiary" />
              </span>
            )}
            {doc.is_favorite && (
              <span role="img" aria-label={t("pz-docs:favorite")} title={t("pz-docs:favorite")}>
                <StarFilled className="size-3.5 text-label-yellow-icon-strong" />
              </span>
            )}
            {doc.has_audience && (
              <span className="text-caption-sm-regular text-tertiary">{t("pz-docs:share.shared")}</span>
            )}
          </span>
        )
      }
      className="gap-1.5 py-3"
      actionItemContainerClassName="gap-x-4 gap-y-1 text-tertiary lg:max-w-[60%]"
      actionableItems={
        <>
          <bdi className="max-w-full truncate lg:w-40" title={doc.project.label}>
            {doc.project.label}
          </bdi>
          {owner && (
            <span className="max-w-full truncate lg:w-40" title={owner}>
              {owner}
            </span>
          )}
          <time className="shrink-0" dateTime={doc.updated_at} title={dateAndTime(doc.updated_at)}>
            {t("pz-docs:updated", { date: dayText(doc.updated_at, currentLocale) })}
          </time>
        </>
      }
    />
  );
}

type Props = {
  workspaceSlug: string;
  query: TDocQuery;
  change: (patch: Partial<TDocQuery>) => void;
};

export const DocsList = observer(function DocsList({ workspaceSlug, query, change }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: viewer } = useUser();
  const search = useDebounce(query.q, 250);
  const ready = search === query.q;
  const { data, error, mutate, isValidating } = useSWR<TDocPage, TPzError>(
    ready && viewer ? ["pz-docs", workspaceSlug, viewer.id, currentLocale, query] : null,
    () => docsService.list(query),
    { keepPreviousData: false, revalidateOnMount: true, revalidateOnFocus: true, shouldRetryOnError: false }
  );

  // Never leave old titles visible after a permission change or a failed refresh.
  if (!viewer || !ready || isValidating) return <ViewListLoader />;
  if (query.project && (error?.code === "not_found" || error?.code === "invalid")) {
    return (
      <EmptyStateDetailed
        align="center"
        title={t("pz-docs:unavailable")}
        actions={[{ label: t("pz-docs:all_projects"), onClick: () => change({ project: null }) }]}
      />
    );
  }
  if (error) return <CouldNotLoad title={t("pz-docs:failed")} retry={mutate} />;
  if (!data) return <ViewListLoader />;
  if (!data.results.length) {
    const filtered = !!(query.q.trim() || query.project);
    const laterPage = query.page > 1;
    return (
      <EmptyStateDetailed
        align="center"
        assetKey={filtered ? "search" : "page"}
        assetClassName="size-40"
        title={t(`pz-docs:empty.${laterPage ? "page" : filtered ? "filtered" : query.tab}`)}
        actions={
          laterPage
            ? [{ label: t("pz-docs:first"), onClick: () => change({ page: 1 }) }]
            : filtered
              ? [{ label: t("pz-docs:clear"), onClick: () => change({ q: "", project: null }) }]
              : undefined
        }
      />
    );
  }
  return (
    <ListLayout>
      {data.results.map((doc) => (
        <DocRow key={doc.id} doc={doc} workspaceSlug={workspaceSlug} />
      ))}
      <DirectoryPagination query={query} change={change} nextPage={data.next_page} label={t("pz-docs:pagination")} />
    </ListLayout>
  );
});
