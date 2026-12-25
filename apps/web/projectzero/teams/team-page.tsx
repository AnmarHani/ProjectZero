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
import { TeamUsage } from "@/projectzero/org/team-usage";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { teamService } from "@/projectzero/services/team.service";
import type { TTeam, TTeamMember } from "@/projectzero/services/team.service";
import { JoinRequests } from "./join-requests";
import { TeamLink } from "./team-link";
import { TeamMembers } from "./team-members";

type Props = { team: TTeam; onChanged: () => void };

/** A team's page: its members and leads, where it has a role, and for whoever chooses the members the switch for
 * asking, the invite link and who waits to join. */
export const TeamPage = observer(function TeamPage({ team, onChanged }: Props) {
  const { t } = useTranslation();
  const members = useSWR<TTeamMember[], TPzError>(["pz-team-members", team.id], () => teamService.members(team.id));
  const choosesMembers = team.waiting !== undefined;
  const [isSwitching, setIsSwitching] = useState(false);
  const hasLead = members.data?.some(({ is_lead }) => is_lead);

  const switchAsking = async (canAsk: boolean) => {
    setIsSwitching(true);
    try {
      await teamService.setCanAsk(team.id, canAsk);
      onChanged();
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-teams:page.not_saved"), message: message || t("pz-common:try_again") });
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
          {team.department ? <bdi>{team.department.name.label}</bdi> : t("pz-teams:organization")}
          {" · "}
          {t("pz-teams:members", { count: team.member_count })}
        </p>
        {members.data && !hasLead && (
          <p className="text-body-xs-regular text-secondary">
            {team.department
              ? t("pz-teams:page.no_lead_department", { department: team.department.name.label })
              : t("pz-teams:page.no_lead_organization")}
          </p>
        )}
      </div>
      <div className={choosesMembers ? "grid gap-6 lg:grid-cols-2" : ""}>
        <div className="flex min-w-0 flex-col gap-6">
          <TeamMembers
            teamId={team.id}
            members={members.data}
            failed={!!members.error}
            reload={members.mutate}
            choosesMembers={choosesMembers}
            onChanged={onChanged}
          />
          <TeamUsage teamId={team.id} rolesOnly />
        </div>
        {choosesMembers && (
          <div className="flex min-w-0 flex-col gap-6">
            <JoinRequests teamId={team.id} onDecided={() => void members.mutate().then(onChanged)} />
            <TeamLink key={team.id} teamId={team.id} />
            <SettingsBoxedControlItem
              title={t("pz-teams:asking.title")}
              description={t("pz-teams:asking.about")}
              control={
                <Switch
                  size="md"
                  aria-label={t("pz-teams:asking.title")}
                  checked={team.can_ask}
                  disabled={isSwitching}
                  onCheckedChange={(next: boolean) => void switchAsking(next)}
                />
              }
            />
          </div>
        )}
      </div>
    </div>
  );
});

/** The team behind an address, or what stands in its place while it loads or when it cannot be shown. */
export function useTeam(teamId: string) {
  return useSWR<TTeam, TPzError>(["pz-team", teamId], () => teamService.team(teamId), {
    shouldRetryOnError: (error: TPzError) => error.code !== "not_found",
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
      title={t("pz-teams:page.could_not_load")}
      rootClassName="m-auto"
      actions={[{ label: t("common.retry"), onClick: onRetry, variant: "secondary" }]}
    />
  );
}
