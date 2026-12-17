// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  HierarchyOutline,
  SendOutline,
  StartDateOutline,
  UserOutline,
  WorkItemsOutline,
} from "@makeplane/propel/icons";
import { PriorityIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { getFileURL, renderFormattedDate } from "@plane/utils";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { IssueDetailSidebarGroup } from "@/components/issues/issue-detail/sidebar-group";
import { useMember } from "@/hooks/store/use-member";
import { OrgdeskWhoCanRead } from "../new-request/who-can-read";
import { AssignSelect } from "../resolve/assign-select";
import { PriorityCell } from "../resolve/priority-cell";
import { OrgdeskStatusSelect } from "../resolve/status-select";
import { RequestStatusIcon } from "../status-chip";
import { RequestTypeIcon } from "../type-icon";
import type { TPerson, TRequestAction, TRequestDetail } from "../types";

type Props = { request: TRequestDetail };

export function RequestTitle({ request: { name, od } }: Props) {
  return (
    <div className="flex flex-col gap-2">
      <bdi className="text-body-xs-medium text-tertiary">{od.number}</bdi>
      <h1 dir="auto" className="text-h3-semibold break-words text-primary">
        {name}
      </h1>
    </div>
  );
}

const Person = observer(function Person({ person: { id, display_name: name } }: { person: TPerson }) {
  const { getUserDetails } = useMember();
  return (
    <>
      <Avatar size="xs" src={getFileURL(getUserDetails(id)?.avatar_url ?? "")} alt={name} aria-hidden="true" />
      <bdi className="min-w-0 truncate">{name}</bdi>
    </>
  );
});

/** What Plane shows under the title of a work item. Each property is a dropdown for those who may change it. */
export const RequestPropertyRow = observer(function RequestPropertyRow({ request }: Props) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const { od, assignee_ids: resolverIds } = request;
  const priority = request.priority ?? "none";
  const resolvers = resolverIds.map((id) => ({ id, display_name: getUserDetails(id)?.display_name ?? "" }));
  const sentOn = renderFormattedDate(od.submitted_at);

  const may = (key: TRequestAction) => od.actions.includes(key);

  const cells: { label: string; value: string; content: ReactNode; control?: ReactNode }[] = [
    {
      label: t("common.status"),
      value: od.status.phrase,
      control: may("set_status") && <OrgdeskStatusSelect request={request} />,
      content: (
        <>
          <RequestStatusIcon status={od.status.standard} className="size-4" />
          <bdi>{od.status.phrase}</bdi>
        </>
      ),
    },
    {
      label: t("common.priority"),
      value: t(priority),
      control: may("set_priority") && <PriorityCell request={request} />,
      content: (
        <>
          <PriorityIcon priority={priority} className="size-4" />
          <span className="truncate">{t(priority)}</span>
        </>
      ),
    },
    {
      label: t("od-requests:resolver"),
      value: resolvers.map(({ display_name }) => display_name).join(", ") || t("od-requests:not_assigned"),
      control: may("assign") && <AssignSelect request={request} />,
      content:
        resolvers.length > 0 ? (
          resolvers.map((person) => <Person key={person.id} person={person} />)
        ) : (
          <>
            <UserOutline className="size-4 shrink-0 text-tertiary" aria-hidden="true" />
            <span className="truncate">{t("od-requests:not_assigned")}</span>
          </>
        ),
    },
    {
      label: t("od-requests:sent"),
      value: sentOn ?? t("od-requests:not_sent"),
      content: (
        <>
          <StartDateOutline className="size-4 shrink-0 text-tertiary" aria-hidden="true" />
          <span className="truncate">
            {sentOn ? t("od-requests:sent_on", { date: sentOn }) : t("od-requests:not_sent")}
          </span>
        </>
      ),
    },
  ];
  return (
    // The line before the first cell of each row is out of sight. The dropdowns keep room for their focus ring.
    <div
      role="group"
      aria-label={t("common.properties")}
      tabIndex={-1}
      data-request-state
      className="-mx-2.5 overflow-hidden px-2.5 outline-none"
    >
      <div className="grid grid-cols-2 items-center gap-y-2 py-0.5 md:-ms-3 md:flex md:flex-wrap">
        {cells.map(({ label, value, content, control }) => (
          <div
            key={label}
            className="max-w-full min-w-0 flex-auto border-subtle max-md:first:col-span-2 max-md:last:col-span-2 md:min-w-24 md:border-s md:ps-3"
          >
            {control ? (
              <div className="-ms-2 pe-1">{control}</div>
            ) : (
              <Tooltip label={`${label}: ${value}`}>
                <div className="flex items-start gap-2 py-1.5 pe-2 text-body-xs-regular text-primary [&>svg]:mt-0.5">
                  <span className="sr-only">{label}</span>
                  {content}
                </div>
              </Tooltip>
            )}
          </div>
        ))}
      </div>
    </div>
  );
});

export function RequestProperties({ request: { od } }: Props) {
  const { t } = useTranslation();
  return (
    <div className="flex w-full flex-col gap-5">
      <h2 className="text-body-sm-semibold text-primary">{t("common.properties")}</h2>
      <IssueDetailSidebarGroup label={t("common.details")}>
        <SidebarPropertyListItem icon={WorkItemsOutline} label={t("od-requests:type")}>
          <div className="flex min-w-0 items-center gap-2 px-2 text-body-xs-regular text-primary">
            <RequestTypeIcon type={od.type} size={16} />
            <bdi className="min-w-0 truncate">{od.type.label}</bdi>
          </div>
        </SidebarPropertyListItem>
        <SidebarPropertyListItem icon={HierarchyOutline} label={t("od-requests:department")}>
          <bdi className="min-w-0 truncate px-2 text-body-xs-regular text-primary">{od.department.label}</bdi>
        </SidebarPropertyListItem>
        {od.requester && (
          <SidebarPropertyListItem icon={UserOutline} label={t("od-requests:requester")}>
            <div className="flex min-w-0 items-center gap-2 px-2 text-body-xs-regular text-primary">
              <Person person={od.requester} />
            </div>
          </SidebarPropertyListItem>
        )}
        {od.submitted_by && (
          <SidebarPropertyListItem icon={SendOutline} label={t("od-requests:sent_by")}>
            <div className="flex min-w-0 items-center gap-2 px-2 text-body-xs-regular text-primary">
              <Person person={od.submitted_by} />
            </div>
          </SidebarPropertyListItem>
        )}
      </IssueDetailSidebarGroup>
      <IssueDetailSidebarGroup label={t("od-requests:who_can_read")}>
        <OrgdeskWhoCanRead readers={od.readers} />
      </IssueDetailSidebarGroup>
    </div>
  );
}
