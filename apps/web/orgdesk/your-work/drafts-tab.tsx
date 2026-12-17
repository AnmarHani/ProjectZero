// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { WorkspaceDraftIssuesRoot } from "@/components/issues/workspace-draft";
import { useWorkspaceDraftIssues } from "@/hooks/store/workspace-draft";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { ListGroup } from "@/orgdesk/components/list-group";
import { requestHref } from "@/orgdesk/components/requests/detail/which-item";
import { LoadMore } from "@/orgdesk/components/requests/list/load-more";
import { OrgdeskRequestRow } from "@/orgdesk/components/requests/list/request-row";
import { useRequestPages } from "@/orgdesk/components/requests/list/use-request-pages";
import { openNewRequest } from "@/orgdesk/components/requests/new-request/open";
import { requestService } from "@/orgdesk/services/request.service";
import { DraftButton } from "./draft-button";

/** Plane's drafts of work items, and above them the requests that were begun and not sent. */
export const DraftsTab = observer(function DraftsTab({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const { rows, error, reload, ...more } = useRequestPages("mine", requestService.mine);
  const { issueIds } = useWorkspaceDraftIssues();
  const [folded, setFolded] = useState<string[]>([]);

  const requests = rows?.filter(({ od }) => od.group === "draft") ?? [];
  const groupOf = (key: "requests" | "work_items", count: number) => {
    const name = t(`od-your-work:drafts.${key}`);
    return {
      name,
      heading: (
        <>
          <span className="text-body-sm-medium text-primary">{name}</span>
          <span className="text-body-xs-medium text-tertiary">{count}</span>
        </>
      ),
      isExpanded: !folded.includes(key),
      onToggle: () =>
        setFolded((keys) => (keys.includes(key) ? keys.filter((other) => other !== key) : [...keys, key])),
    };
  };
  const workItems = (
    <WorkspaceDraftIssuesRoot
      workspaceSlug={workspaceSlug}
      emptyState={
        rows && requests.length === 0 ? (
          <EmptyStateDetailed
            align="center"
            assetKey="draft"
            assetClassName="size-40"
            title={t("od-your-work:drafts.empty")}
            description={t("od-your-work:drafts.empty_text")}
            customButton={<DraftButton />}
          />
        ) : null
      }
    />
  );

  return (
    <div className="assistant-room vertical-scrollbar scrollbar-lg size-full overflow-y-auto">
      {!rows && error && <CouldNotLoad title={t("od-your-work:drafts.could_not_load")} retry={reload} />}
      {requests.length > 0 && (
        <ListGroup {...groupOf("requests", requests.length)}>
          {requests.map((request) => (
            <OrgdeskRequestRow
              key={request.id}
              request={request}
              href={requestHref(workspaceSlug, request.od.number)}
              isOpen={false}
              onOpen={() => openNewRequest({ requestId: request.id })}
            />
          ))}
          <LoadMore {...more} />
        </ListGroup>
      )}
      {issueIds.length > 0 ? <ListGroup {...groupOf("work_items", issueIds.length)}>{workItems}</ListGroup> : workItems}
    </div>
  );
});
