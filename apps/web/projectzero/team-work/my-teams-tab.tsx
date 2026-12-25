// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { GroupOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { ListLayoutLoader } from "@/components/ui/loader/layouts/list-layout-loader";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { ListGroup } from "@/projectzero/components/list-group";
import { Chip } from "@/projectzero/components/requests/chip";
import { ProjectZeroRequestPanel } from "@/projectzero/components/requests/detail/request-panel";
import { useOpenRequest } from "@/projectzero/components/requests/detail/use-open-request";
import { requestHref } from "@/projectzero/components/requests/detail/which-item";
import { PersonChip, RequestRowFrame } from "@/projectzero/components/requests/list/request-row";
import { useWorkTabs } from "@/projectzero/your-work/use-work-tabs";
import type { TTeamItem, TTeam } from "./commands";
import { TakeJoin } from "./take-join";
import { useMyTeams } from "./use-teams";

export function TeamItem({
  item,
  team,
  peek,
}: {
  item: TTeamItem;
  team?: TTeam;
  peek?: ReturnType<typeof useOpenRequest>;
}) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const navigate = useNavigate();
  const href = requestHref(workspaceSlug, item.ref);
  const date = item.due && renderFormattedDate(item.due);
  const panel = item.kind === "request" ? peek : undefined;
  return (
    <RequestRowFrame
      number={item.ref}
      name={item.name}
      href={href}
      isOpen={panel?.number === item.ref}
      onOpen={() => (panel ? panel.open(item.ref) : void navigate(href))}
      actions={item.can.length > 0 && <TakeJoin target={item} number={item.ref} can={item.can} />}
    >
      {team && <Chip label={team.label} icon={<GroupOutline className="size-3.5" />} />}
      <Chip label={item.place.label} />
      <Chip label={item.status.label} />
      {date && <Chip label={date} />}
      {item.assignees.length ? (
        item.assignees.map((person) => <PersonChip key={person.id} person={person} label={person.display_name} />)
      ) : (
        <Chip label={t("pz-team-work:nobody")} />
      )}
    </RequestRowFrame>
  );
}

export function MyTeamsTab() {
  const { t } = useTranslation();
  const { workspaceSlug, userId } = useParams();
  const tabs = useWorkTabs();
  const { data, error, mutate } = useMyTeams(!!tabs.myTeams);
  const peek = useOpenRequest();
  const [collapsed, setCollapsed] = useState<string[]>([]);
  if (tabs.error || error)
    return <CouldNotLoad title={t("pz-team-work:failed")} retry={() => (tabs.error ? tabs.refresh() : mutate())} />;
  if (!tabs.isLoading && !tabs.myTeams) return <Navigate replace to={`/${workspaceSlug}/profile/${userId}/`} />;
  if (!data) return <ListLayoutLoader />;
  if (!data.length)
    return (
      <EmptyStateDetailed
        align="center"
        assetKey="work-item"
        assetClassName="size-40"
        title={t("pz-team-work:empty")}
        description={t("pz-team-work:empty_text")}
      />
    );
  return (
    <div
      role="group"
      aria-label={t("pz-team-work:tab")}
      tabIndex={-1}
      data-request-list
      className="vertical-scrollbar scrollbar-lg size-full overflow-y-auto outline-none"
    >
      {data.map(({ team, items }) => (
        <ListGroup
          key={team.id}
          name={team.label}
          isExpanded={!collapsed.includes(team.id)}
          onToggle={() =>
            setCollapsed((ids) => (ids.includes(team.id) ? ids.filter((id) => id !== team.id) : [...ids, team.id]))
          }
          heading={
            <>
              <GroupOutline aria-hidden="true" className="size-4 shrink-0 text-tertiary" />
              <bdi className="truncate text-body-sm-medium text-primary">{team.label}</bdi>
              <span className="text-body-xs-medium text-tertiary">{items.length}</span>
            </>
          }
        >
          {items.map((item) => (
            <TeamItem key={item.id} item={item} peek={peek} />
          ))}
        </ListGroup>
      ))}
      {peek.number && <ProjectZeroRequestPanel number={peek.number} onClose={peek.close} />}
    </div>
  );
}
