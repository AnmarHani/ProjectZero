// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import { observer } from "mobx-react";
import { Switch } from "@makeplane/propel/components/switch";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TProject } from "@plane/types";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";
import { useProject } from "@/hooks/store/use-project";
import { OrgdeskTimeLock } from "./lock-control";

/** Plane keeps the switch on the project and sends it with its details, though its types leave it out. */
type TWithTime = { is_time_tracking_enabled?: boolean };

type Props = {
  workspaceSlug: string;
  projectId: string;
  isAdmin: boolean;
};

/** The switch "Time tracking" among the project's features (TK-452, FR-25.1). Plane saves it as any other. */
export const OrgdeskTimeTrackingFeature = observer(function OrgdeskTimeTrackingFeature(props: Props) {
  const { workspaceSlug, projectId, isAdmin } = props;
  const { t } = useTranslation();
  const { getProjectById, updateProject, fetchProjectDetails } = useProject();
  const project = getProjectById(projectId) as (TProject & TWithTime) | undefined;
  const value = project?.is_time_tracking_enabled;

  useEffect(() => {
    // The list of projects leaves the switch out; their details have it.
    if (project && value === undefined) void fetchProjectDetails(workspaceSlug, projectId).catch(() => undefined);
  }, [fetchProjectDetails, project, projectId, value, workspaceSlug]);

  const change = async (next: boolean) => {
    try {
      await updateProject(workspaceSlug, projectId, { is_time_tracking_enabled: next } as Partial<TProject>);
      setToast({ type: "success", title: t(next ? "od-time:feature.on" : "od-time:feature.off") });
    } catch {
      setToast({ type: "error", title: t("od-time:feature.not_changed"), message: t("od-common:try_again") });
    }
  };

  return (
    <SettingsBoxedControlItem
      title={t("od-time:feature.title")}
      description={t("od-time:feature.about")}
      control={
        <Switch
          size="sm"
          aria-label={t("od-time:feature.title")}
          checked={Boolean(value)}
          disabled={!isAdmin || value === undefined}
          onCheckedChange={(next: boolean) => void change(next)}
        />
      }
      footer={value ? <OrgdeskTimeLock projectId={projectId} /> : undefined}
    />
  );
});
