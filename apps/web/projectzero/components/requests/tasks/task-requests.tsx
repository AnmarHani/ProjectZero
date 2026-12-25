// SPDX-License-Identifier: AGPL-3.0-only

import { Link, useParams } from "react-router";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { LinkOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestService } from "@/projectzero/services/request.service";
import { requestHref } from "../detail/which-item";

/** The requests that led to a task, among the properties of its page. Absent for a task that has none. A request that
 * the reader may not open is only named as private. */
export function ProjectZeroTaskRequests({ issueId }: { issueId: string }) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { data: me } = useUser();
  // The key begins like those that a command on a request loads again.
  const { data, error, mutate } = useSWR(
    me?.id ? ["pz-requests-of-task", me.id, issueId] : null,
    () => requestService.ofTask(issueId),
    { shouldRetryOnError: false }
  );
  const isLost = (error as TPzError | undefined)?.code === "not_found";
  if (isLost || (!error && !data?.results.length)) return null;
  return (
    <SidebarPropertyListItem icon={LinkOutline} label={t("pz-request-tasks:requests")}>
      {error ? (
        <div role="alert" className="flex flex-wrap items-center gap-2 px-2 text-body-xs-regular text-secondary">
          {t("pz-request-tasks:could_not_load")}
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("common.retry")}
            onClick={() => void mutate()}
          />
        </div>
      ) : (
        <ul className="flex min-w-0 flex-col gap-1 px-2 py-1 text-body-xs-regular">
          {data?.results.map(({ id, request }) => (
            <li key={id} className="min-w-0 truncate">
              {request ? (
                <Link to={requestHref(workspaceSlug, request.number)} className="text-primary hover:underline">
                  <bdi className="text-tertiary">{request.number}</bdi> <bdi>{request.name}</bdi>
                </Link>
              ) : (
                <span className="text-tertiary">{t("pz-request-tasks:private_request")}</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </SidebarPropertyListItem>
  );
}
