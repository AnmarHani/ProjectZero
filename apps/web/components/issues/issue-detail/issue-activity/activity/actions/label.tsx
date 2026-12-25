/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { LabelsOutline } from "@makeplane/propel/icons";
// hooks
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useLabel } from "@/hooks/store/use-label";
import { Sentence } from "@/projectzero/i18n/sentence"; // PROJECTZERO-PATCH(W20)
import { labelName } from "@/projectzero/i18n/state-name"; // PROJECTZERO-PATCH(W20)
// components
import { IssueActivityBlockComponent, IssueLink, LabelActivityChip } from "./";

type TIssueLabelActivity = { activityId: string; showIssue?: boolean; ends: "top" | "bottom" | undefined };

export const IssueLabelActivity = observer(function IssueLabelActivity(props: TIssueLabelActivity) {
  const { activityId, showIssue = true, ends } = props;
  // hooks
  const {
    activity: { getActivityById },
  } = useIssueDetail();
  const { getLabelById } = useLabel();

  const activity = getActivityById(activityId);
  if (!activity) return <></>;
  // PROJECTZERO-PATCH(W20) begin
  const isAdded = activity.old_value === "";
  const label = getLabelById((isAdded ? activity.new_identifier : activity.old_identifier) ?? "");
  const name = (isAdded ? activity.new_value : activity.old_value) ?? "";
  const event = isAdded ? "label_added" : "label_removed";
  // PROJECTZERO-PATCH(W20) end
  return (
    <IssueActivityBlockComponent
      icon={<LabelsOutline height={14} width={14} className="text-secondary" />}
      activityId={activityId}
      ends={ends}
    >
      {/* PROJECTZERO-PATCH(W20) */}
      <Sentence
        id={`pz-screens:history.${event}${showIssue ? "_item" : ""}`}
        parts={{
          label: <LabelActivityChip name={labelName({ name, name_ar: label?.name_ar })} color={label?.color} />,
          item: <IssueLink activityId={activityId} />,
        }}
      />
    </IssueActivityBlockComponent>
  );
});
