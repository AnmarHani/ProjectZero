// SPDX-License-Identifier: AGPL-3.0-only

import { GroupOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { NotFound } from "@/projectzero/components/not-found";
import { TeamPage, TeamPageFailed, TeamPageLoading, useTeam } from "@/projectzero/teams/team-page";
import type { Route } from "./+types/page";

/** A team's page. Who may not see the team finds no team here. */
export default function TeamRoute({ params: { workspaceSlug, teamId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { data: team, error, mutate } = useTeam(teamId);

  if (error?.code === "not_found") return <NotFound />;

  const body = () => {
    if (team) return <TeamPage team={team} onChanged={() => void mutate()} />;
    if (error) return <TeamPageFailed onRetry={() => void mutate()} />;
    return <TeamPageLoading />;
  };

  return (
    <>
      <PageHead title={team?.name.label ?? t("pz-teams:title")} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={t("pz-teams:title")}
                      href={`/${workspaceSlug}/teams`}
                      icon={<GroupOutline className="size-4 text-tertiary" />}
                    />
                  }
                />
                {team && <Breadcrumbs.Item component={<BreadcrumbLink label={team.name.label} isLast />} />}
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <div className="vertical-scrollbar scrollbar-md h-full w-full overflow-y-auto">
        <div className="mx-auto flex w-full max-w-5xl flex-col px-6 py-8">{body()}</div>
      </div>
    </>
  );
}
