// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Switch } from "@makeplane/propel/components/switch";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";
import { useUser } from "@/hooks/store/user";
import { TeamUsage } from "@/orgdesk/org/team-usage";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { teamService } from "@/orgdesk/services/team.service";
import type { TTeam, TTeamMember } from "@/orgdesk/services/team.service";
import { useAccess } from "@/orgdesk/store/use-access";
import { JoinRequests } from "./join-requests";
import { TeamLink } from "./team-link";
import { TeamMembers } from "./team-members";

/** Whether the reader chooses the members of a team, as `teams.which` says on the server. */
const useChoosesMembers = (team: TTeam | undefined, members: TTeamMember[] | undefined) => {
  const { data: me } = useUser();
  const { can } = useAccess();
  if (!team) return false;
  if (can("org.groups.manage")) return true;
  if (team.department && can("dept.members.manage", { department: team.department.id })) return true;
  return !!members?.some(({ id, is_lead }) => is_lead && id === me?.id);
};

type Props = { team: TTeam; onChanged: () => void };

/** A team's page (FR-03): its members and leads, where it has a role, and for whoever chooses the members the switch for
 * asking, the invite link and who waits to join. */
export const TeamPage = observer(function TeamPage({ team, onChanged }: Props) {
  const { t } = useTranslation();
  const members = useSWR<TTeamMember[], TOdError>(["od-team-members", team.id], () => teamService.members(team.id));
  const choosesMembers = useChoosesMembers(team, members.data);
  const [isSwitching, setIsSwitching] = useState(false);
  const hasLead = members.data?.some(({ is_lead }) => is_lead);

  const switchAsking = async (canAsk: boolean) => {
    setIsSwitching(true);
    try {
      await teamService.setCanAsk(team.id, canAsk);
      onChanged();
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({ type: "error", title: t("od-teams:page.not_saved"), message: message || t("od-common:try_again") });
    }
    setIsSwitching(false);
  };

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-1">
        <h1 className="text-h4-medium break-words text-primary">
          <bdi>{team.name.label}</bdi>
        </h1>
        <p className="text-body-xs-regular text-tertiary">
          {team.department ? <bdi>{team.department.name.label}</bdi> : t("od-teams:organization")}
          {" · "}
          {t("od-teams:members", { count: team.member_count })}
        </p>
        {members.data && !hasLead && (
          <p className="text-body-xs-regular text-secondary">
            {team.department
              ? t("od-teams:page.no_lead_department", { department: team.department.name.label })
              : t("od-teams:page.no_lead_organization")}
          </p>
        )}
      </div>
      <TeamMembers
        teamId={team.id}
        members={members.data}
        failed={!!members.error}
        reload={members.mutate}
        choosesMembers={choosesMembers}
        onChanged={onChanged}
      />
      {choosesMembers && (
        <>
          <JoinRequests teamId={team.id} onDecided={() => void members.mutate().then(onChanged)} />
          <TeamLink teamId={team.id} />
          <SettingsBoxedControlItem
            title={t("od-teams:asking.title")}
            description={t("od-teams:asking.about")}
            control={
              <Switch
                size="md"
                aria-label={t("od-teams:asking.title")}
                checked={team.can_ask}
                disabled={isSwitching}
                onCheckedChange={(next: boolean) => void switchAsking(next)}
              />
            }
          />
        </>
      )}
      <TeamUsage teamId={team.id} />
    </div>
  );
});

/** The team behind an address, or what stands in its place while it loads or when it cannot be shown. */
export function useTeam(teamId: string) {
  return useSWR<TTeam, TOdError>(["od-team", teamId], () => teamService.team(teamId), {
    shouldRetryOnError: (error: TOdError) => error.code !== "not_found",
  });
}

export function TeamPageLoading() {
  return (
    <Loader className="flex flex-col gap-3">
      <Loader.Item height="30px" width="40%" />
      <Loader.Item height="15px" width="60%" />
      <Loader.Item height="15px" width="60%" />
    </Loader>
  );
}

export function TeamPageFailed({ onRetry }: { onRetry: () => void }) {
  const { t } = useTranslation();
  return (
    <EmptyStateCompact
      assetKey="unknown"
      title={t("od-teams:page.could_not_load")}
      rootClassName="m-auto"
      actions={[{ label: t("common.retry"), onClick: onRetry, variant: "secondary" }]}
    />
  );
}
