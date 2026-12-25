// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import useSWRInfinite from "swr/infinite";
import { TextButton } from "@makeplane/propel/components/text-button";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import type { TIssuesResponse, TProfileViews } from "@plane/types";
import { useIssues } from "@/hooks/store/use-issues";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import { UserService } from "@/services/user.service";
import { WorkspaceService } from "@/services/workspace.service";
import { profileScope } from "./settings";

const users = new UserService();
const workspaces = new WorkspaceService();

/** The dated calendar uses the Plane store. Its undated page must not replace the visible month. */
export const UndatedWork = observer(function UndatedWork({ profile }: { profile?: TProfileViews }) {
  const { t } = useTranslation();
  const { workspaceSlug, userId, globalViewId } = useParams();
  const { data: user } = useUser();
  const { getProjectById } = useProject();
  const { issuesFilter } = useIssues(profile ? EIssuesStoreType.PROFILE : EIssuesStoreType.GLOBAL);
  const id = (profile ? userId : globalViewId)?.toString();
  const slug = workspaceSlug?.toString();
  const params = id && {
    ...issuesFilter.getFilterParams({ canGroup: false, perPageCount: 20 }, id, undefined, undefined, undefined),
    ...(profile ? profileScope(profile, id, user?.id, true) : {}),
    no_due_date: "1",
  };
  const getKey = (_index: number, last: TIssuesResponse | null) => {
    if (!slug || !id || !user || !params || (last && !last.next_page_results)) return null;
    return [
      "work-undated",
      user.id,
      slug,
      id,
      profile,
      { ...params, cursor: last?.next_cursor ?? params.cursor },
    ] as const;
  };
  const { data, error, isValidating, mutate, setSize } = useSWRInfinite<TIssuesResponse, Error, typeof getKey>(
    getKey,
    ([, , workspace, subject, tab, query]) =>
      tab ? users.getUserProfileIssues(workspace, subject, query) : workspaces.getViewIssues(workspace, query),
    { shouldRetryOnError: false, revalidateFirstPage: false }
  );

  const rows = data?.flatMap((page) => (Array.isArray(page.results) ? page.results : []));
  if (error)
    return (
      <div role="alert" className="flex shrink-0 items-center gap-2 px-4 py-1 text-body-xs-regular">
        {t("pz-assistant:window.no_due_date")} · {t("pz-common:try_again")}
        <TextButton size="md" variant="primary" label={t("common.retry")} onClick={() => void mutate()} />
      </div>
    );
  if (!rows?.length) return null;
  return (
    <details className="shrink-0 border-b border-subtle px-4 text-body-sm-regular">
      <summary className="cursor-pointer py-2 text-secondary hover:text-primary focus-visible:ring-2 focus-visible:ring-accent-strong">
        {t("pz-assistant:window.no_due_date")} ({data?.[0].total_count ?? rows.length})
      </summary>
      <div className="max-h-40 overflow-auto">
        {rows.map((item) => {
          const code = item.project_id && getProjectById(item.project_id)?.identifier;
          return item.project_id ? (
            <Link
              key={item.id}
              href={`/${slug}/projects/${item.project_id}/issues/${item.id}/`}
              className="flex min-h-9 items-baseline gap-2 rounded px-2 py-2 hover:bg-layer-1-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset max-md:min-h-11"
            >
              {code && (
                <bdi dir="ltr" className="text-caption-md-medium text-tertiary">
                  {code}-{item.sequence_id}
                </bdi>
              )}
              <bdi className="min-w-0 wrap-anywhere text-primary">{item.name}</bdi>
            </Link>
          ) : (
            <p key={item.id} dir="auto">
              {item.name}
            </p>
          );
        })}
        {data?.at(-1)?.next_page_results && (
          <TextButton
            size="md"
            variant="primary"
            label={t("common.load_more")}
            disabled={isValidating}
            onClick={() => void setSize((size) => size + 1)}
          />
        )}
      </div>
    </details>
  );
});
