// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { GroupOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import type { TRequestDetail } from "@/projectzero/components/requests/types";
import type { TTarget, TTeam } from "./commands";
import { TakeJoin } from "./take-join";
import { TeamSelect } from "./team-select";
import type { TScope } from "./team-work.service";
import { useTaskTeam, useTeamChange, useTeamOptions } from "./use-teams";

type Props = {
  target: TTarget;
  scope: TScope;
  team: TTeam | null;
  can: string[];
  unassigned: boolean;
  editable: boolean;
};

function TeamRow({ target, scope, team, can, unassigned, editable }: Props) {
  const { t } = useTranslation();
  const { run, busy } = useTeamChange(target);
  const { data, error } = useTeamOptions(editable ? scope : null);
  if (!team && !data?.length && !error) return null;
  return (
    <SidebarPropertyListItem icon={GroupOutline} label={t("pz-team-work:team")}>
      <div className="flex min-w-0 flex-wrap items-center gap-1 text-body-xs-regular text-primary">
        {editable ? (
          <TeamSelect scope={scope} team={team} onChange={(next) => void run("set", next?.id)} disabled={busy} />
        ) : (
          <bdi className="min-w-0 truncate px-2">{team?.label}</bdi>
        )}
        {team && unassigned && <span className="px-2 text-secondary">{t("pz-team-work:nobody")}</span>}
        {team && <TakeJoin target={target} can={can} />}
      </div>
    </SidebarPropertyListItem>
  );
}

export function ProjectZeroTeamRow({
  projectId,
  issueId,
  disabled,
}: {
  projectId: string;
  issueId: string;
  disabled: boolean;
}) {
  const { data } = useTaskTeam(issueId);
  if (!data) return null;
  return (
    <TeamRow
      scope={{ project: projectId }}
      target={{ kind: "task", id: issueId }}
      team={data.team}
      unassigned={!data.assignees.length}
      editable={!disabled && data.can.includes("set")}
      can={disabled ? [] : data.can}
    />
  );
}

export function RequestTeamRow({ request: { id, pz, assignee_ids } }: { request: TRequestDetail }) {
  return (
    <TeamRow
      scope={{ type: pz.type.id }}
      target={{ kind: "request", id }}
      team={pz.team ?? null}
      unassigned={!assignee_ids.length}
      editable={pz.actions.includes("give_to_team")}
      can={pz.actions}
    />
  );
}

export function TeamValue({ issueId }: { issueId: string }) {
  const { data } = useTaskTeam(issueId);
  return data?.team ? <bdi className="min-w-0 truncate">{data.team.label}</bdi> : null;
}
