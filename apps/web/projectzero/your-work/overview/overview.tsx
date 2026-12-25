// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import Link from "next/link";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { LockOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import useSWR from "swr";
import { ContentWrapper } from "@plane/blocks/layout";
import { EIssuesStoreType } from "@plane/types";
import { DashboardWidgets } from "@/components/home/home-dashboard-widgets";
import { HomePeekOverviewsRoot } from "@/components/issues/peek-overview/peek-overviews";
import { useHome } from "@/hooks/store/use-home";
import { IssuesStoreContext } from "@/hooks/use-issue-layout-store";
import { MyTeamsBlock } from "@/projectzero/team-work/my-teams-block";
import { AssignedToMe } from "./assigned";
import { Counters } from "./counters";
import { FirstSteps } from "./first-steps";
import { PersonalTasks } from "./personal-tasks";
import { WhatDoYouNeed } from "./what-do-you-need";

/** `root` is the address of the person's "Your work", without the slash at its end. */
export type TOverviewProps = { workspaceSlug: string; root: string };

type Props = { workspaceSlug: string; userId: string };

/** The start page: what waits for the person, what is assigned to them, and their own things beside it. */
export const Overview = observer(function Overview({ workspaceSlug, userId }: Props) {
  const { t } = useTranslation();
  const { fetchWidgets } = useHome();
  useSWR(["pz-home-widgets", userId, workspaceSlug], () => fetchWidgets(workspaceSlug), { revalidateOnFocus: false });

  const place = { workspaceSlug, root: `/${workspaceSlug}/profile/${userId}` };
  return (
    <IssuesStoreContext.Provider value={EIssuesStoreType.PROFILE}>
      <HomePeekOverviewsRoot />
      <ContentWrapper className="assistant-room @container">
        <div className="mx-auto grid w-full max-w-[75rem] items-start gap-4 @[56rem]:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="flex items-center gap-2 md:hidden">
            <LockOutline className="size-4 text-tertiary" aria-hidden="true" />
            <AnchorButton
              variant="primary"
              size="md"
              label={t("pz-personal:private_tab")}
              render={<Link href={`${place.root}/personal-tasks/`} />}
            />
            <span className="text-body-xs-regular text-secondary">{t("pz-your-work:personal.only_you")}</span>
          </div>
          <div className="empty:hidden @[56rem]:col-span-2">
            <Counters {...place} />
          </div>
          <div className="flex min-w-0 flex-col gap-4">
            <FirstSteps {...place} />
            <AssignedToMe {...place} />
            <MyTeamsBlock {...place} />
          </div>
          <div className="flex min-w-0 flex-col gap-4">
            <WhatDoYouNeed />
            <PersonalTasks {...place} />
            <DashboardWidgets />
          </div>
        </div>
      </ContentWrapper>
    </IssuesStoreContext.Provider>
  );
});
