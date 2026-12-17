// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import useSWR from "swr";
import { ContentWrapper } from "@plane/blocks/layout";
import { EIssuesStoreType } from "@plane/types";
import { DashboardWidgets } from "@/components/home/home-dashboard-widgets";
import { HomePeekOverviewsRoot } from "@/components/issues/peek-overview/peek-overviews";
import { useHome } from "@/hooks/store/use-home";
import { IssuesStoreContext } from "@/hooks/use-issue-layout-store";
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
  const { fetchWidgets } = useHome();
  useSWR(["od-home-widgets", userId, workspaceSlug], () => fetchWidgets(workspaceSlug), { revalidateOnFocus: false });

  const place = { workspaceSlug, root: `/${workspaceSlug}/profile/${userId}` };
  return (
    <IssuesStoreContext.Provider value={EIssuesStoreType.PROFILE}>
      <HomePeekOverviewsRoot />
      <ContentWrapper className="assistant-room @container">
        <div className="mx-auto grid w-full max-w-[75rem] items-start gap-4 @[56rem]:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="empty:hidden @[56rem]:col-span-2">
            <Counters {...place} />
          </div>
          {/* The work of the person's teams will follow here. */}
          <div className="flex min-w-0 flex-col gap-4">
            <FirstSteps {...place} />
            <AssignedToMe {...place} />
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
