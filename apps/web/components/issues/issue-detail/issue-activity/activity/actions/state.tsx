/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// hooks
import { StateOutline } from "@makeplane/propel/icons";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { Sentence } from "@/projectzero/i18n/sentence"; // PROJECTZERO-PATCH(W20)
import { KeptName } from "@/projectzero/components/kept-name"; // PROJECTZERO-PATCH(W20)
// components
import { IssueActivityBlockComponent, IssueLink } from "./";
// icons

type TIssueStateActivity = { activityId: string; showIssue?: boolean; ends: "top" | "bottom" | undefined };

export const IssueStateActivity = observer(function IssueStateActivity(props: TIssueStateActivity) {
  const { activityId, showIssue = true, ends } = props;
  // hooks
  const {
    activity: { getActivityById },
  } = useIssueDetail();

  const activity = getActivityById(activityId);

  if (!activity) return <></>;
  return (
    <IssueActivityBlockComponent
      icon={<StateOutline className="h-4 w-4 flex-shrink-0 text-secondary" />}
      activityId={activityId}
      ends={ends}
    >
      <>
        {/* PROJECTZERO-PATCH(W20) */}
        <Sentence
          id={showIssue ? "pz-screens:history.state_of_item" : "pz-screens:history.state"}
          parts={{
            state: (
              <span className="font-medium text-primary">
                {activity.new_value && <KeptName kind="state" id={activity.new_identifier} name={activity.new_value} />}
              </span>
            ),
            item: <IssueLink activityId={activityId} />,
          }}
        />
        .
      </>
    </IssueActivityBlockComponent>
  );
});
