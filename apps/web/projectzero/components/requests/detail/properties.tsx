// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Link, useParams } from "react-router";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  HierarchyOutline,
  LinkOutline,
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
import { RequestTarget } from "@/projectzero/departments/requests/row";
import { RequestTeamRow } from "@/projectzero/team-work/team-row";
import { ProjectZeroTimeSection } from "@/projectzero/time/panel-section";
import { ShareWithAdmins } from "../readers/share-with-admins";
import { ProjectZeroWhoCanRead } from "../readers/who-can-read";
import { AssignSelect } from "../resolve/assign-select";
import { PriorityCell } from "../resolve/priority-cell";
import { ProjectZeroStatusSelect } from "../resolve/status-select";
import { RequestStatusIcon } from "../status-chip";
import { RequestTypeIcon } from "../type-icon";
import type { TPerson, TRequestAction, TRequestDetail } from "../types";
import { requestHref } from "./which-item";

type Props = { request: TRequestDetail };

export function RequestTitle({ request: { name, pz } }: Props) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <bdi className="text-body-xs-medium text-tertiary">{pz.number}</bdi>
        <RequestTarget step={pz.step} target={pz.target} />
      </div>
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
  const { pz, assignee_ids: resolverIds } = request;
  const priority = request.priority ?? "none";
  const resolvers =
    pz.assignees ?? resolverIds.map((id) => ({ id, display_name: getUserDetails(id)?.display_name ?? "" }));
  const sentOn = renderFormattedDate(pz.submitted_at);

  const may = (key: TRequestAction) => pz.actions.includes(key);

  const cells: { label: string; value: string; content: ReactNode; control?: ReactNode }[] = [
    {
      label: t("common.status"),
      value: pz.status.phrase,
      control: may("set_status") && <ProjectZeroStatusSelect request={request} />,
      content: (
        <>
          <RequestStatusIcon status={pz.status.standard} className="size-4" />
          <bdi>{pz.status.phrase}</bdi>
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
      label: t("pz-requests:resolver"),
      value: resolvers.map(({ display_name }) => display_name).join(", ") || t("pz-requests:not_assigned"),
      control: may("assign") && (
        <div className="flex flex-wrap items-center gap-1">
          <AssignSelect request={request} />
          {resolvers
            .filter((person) => person.id !== resolverIds[0])
            .map((person) => (
              <Person key={person.id} person={person} />
            ))}
        </div>
      ),
      content:
        resolvers.length > 0 ? (
          resolvers.map((person) => <Person key={person.id} person={person} />)
        ) : (
          <>
            <UserOutline className="size-4 shrink-0 text-tertiary" aria-hidden="true" />
            <span className="truncate">{t("pz-requests:not_assigned")}</span>
          </>
        ),
    },
    {
      label: t("pz-requests:sent"),
      value: sentOn ?? t("pz-requests:not_sent"),
      content: (
        <>
          <StartDateOutline className="size-4 shrink-0 text-tertiary" aria-hidden="true" />
          <span className="truncate">
            {sentOn ? t("pz-requests:sent_on", { date: sentOn }) : t("pz-requests:not_sent")}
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
      <RequestTeamRow request={request} />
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

function OtherRequests({ label, numbers }: { label: string; numbers: string[] }) {
  const { workspaceSlug = "" } = useParams();
  return (
    <SidebarPropertyListItem icon={LinkOutline} label={label}>
      <div className="flex min-w-0 flex-wrap gap-x-3 px-2 text-body-xs-regular">
        {numbers.map((number) => (
          <Link key={number} to={requestHref(workspaceSlug, number)} className="text-accent-primary hover:underline">
            <bdi>{number}</bdi>
          </Link>
        ))}
      </div>
    </SidebarPropertyListItem>
  );
}

export function RequestProperties({ request }: Props) {
  const { t } = useTranslation();
  const { id, pz } = request;
  return (
    <div className="flex w-full flex-col gap-5">
      <h2 className="text-body-sm-semibold text-primary">{t("common.properties")}</h2>
      <IssueDetailSidebarGroup label={t("common.details")}>
        <SidebarPropertyListItem icon={WorkItemsOutline} label={t("pz-requests:type")}>
          <div className="flex min-w-0 items-center gap-2 px-2 text-body-xs-regular text-primary">
            <RequestTypeIcon type={pz.type} size={16} />
            <bdi className="min-w-0 truncate">{pz.type.label}</bdi>
          </div>
        </SidebarPropertyListItem>
        <SidebarPropertyListItem icon={HierarchyOutline} label={t("pz-requests:department")}>
          <bdi className="min-w-0 truncate px-2 text-body-xs-regular text-primary">{pz.department.label}</bdi>
        </SidebarPropertyListItem>
        {pz.requester && (
          <SidebarPropertyListItem icon={UserOutline} label={t("pz-requests:requester")}>
            <div className="flex min-w-0 items-center gap-2 px-2 text-body-xs-regular text-primary">
              <Person person={pz.requester} />
            </div>
          </SidebarPropertyListItem>
        )}
        {pz.submitted_by && (
          <SidebarPropertyListItem icon={SendOutline} label={t("pz-requests:sent_by")}>
            <div className="flex min-w-0 items-center gap-2 px-2 text-body-xs-regular text-primary">
              <Person person={pz.submitted_by} />
            </div>
          </SidebarPropertyListItem>
        )}
        {pz.looked_after_by && (
          <SidebarPropertyListItem icon={UserOutline} label={t("pz-requests:looked_after_by")}>
            <div className="flex min-w-0 items-center gap-2 px-2 text-body-xs-regular text-primary">
              <Person person={pz.looked_after_by} />
            </div>
          </SidebarPropertyListItem>
        )}
        {pz.asked_before && <OtherRequests label={t("pz-requests:asked_before")} numbers={[pz.asked_before]} />}
        {pz.asked_again.length > 0 && <OtherRequests label={t("pz-requests:asked_again")} numbers={pz.asked_again} />}
      </IssueDetailSidebarGroup>
      <IssueDetailSidebarGroup label={t("pz-requests:who_can_read")}>
        <ProjectZeroWhoCanRead readers={pz.readers} isSent={!!pz.submitted_at} />
        <ShareWithAdmins request={request} />
      </IssueDetailSidebarGroup>
      {/* Only for those who resolve it. For everybody else there is no time on a request. */}
      <ProjectZeroTimeSection issueId={id} archived={false} />
    </div>
  );
}
