// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { HourglassOutline } from "@makeplane/propel/icons";
import { IssueActivityBlockComponent } from "@/components/issues/issue-detail/issue-activity/activity/actions";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { Sentence } from "@/projectzero/i18n/sentence";
import { useEffortText, useMinutesADay } from "./use-effort";

type Props = { activityId: string; ends: "top" | "bottom" | undefined };

/** A changed time estimate in the history of a work item. */
export const ProjectZeroEffortActivity = observer(function ProjectZeroEffortActivity({ activityId, ends }: Props) {
  const {
    activity: { getActivityById },
  } = useIssueDetail();
  const day = useMinutesADay();
  const say = useEffortText();
  const minutes = Number(getActivityById(activityId)?.new_value);
  if (!day) return null;
  return (
    <IssueActivityBlockComponent
      icon={<HourglassOutline className="size-3.5 text-secondary" />}
      activityId={activityId}
      ends={ends}
    >
      <Sentence
        id={`pz-effort:${minutes ? "changed" : "removed"}`}
        parts={{ time: <span className="font-medium text-primary">{say(minutes, day)}</span> }}
      />
    </IssueActivityBlockComponent>
  );
});
