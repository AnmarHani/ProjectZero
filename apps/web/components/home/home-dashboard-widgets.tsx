/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// PROJECTZERO-PATCH(W19) begin
import { useParams } from "next/navigation";
// PROJECTZERO-PATCH(W19) end
// plane imports
import type { THomeWidgetKeys, THomeWidgetProps } from "@plane/types";
// hooks
import { useHome } from "@/hooks/store/use-home";
import { useProject } from "@/hooks/store/use-project";
import { projectZeroHomeWidgets } from "@/projectzero/home/widgets"; // PROJECTZERO-PATCH(W30)
// local imports
// PROJECTZERO-PATCH(W19) begin
import { HomeLoader, RecentActivityWidget } from "./widgets";
// PROJECTZERO-PATCH(W19) end
import { DashboardQuickLinks } from "./widgets/links";
import { ManageWidgetsModal } from "./widgets/manage";

export const HOME_WIDGETS_LIST: {
  [key in THomeWidgetKeys]: {
    component: React.FC<THomeWidgetProps> | null;
    fullWidth: boolean;
    title: string;
  };
} = {
  quick_links: {
    component: DashboardQuickLinks,
    fullWidth: false,
    title: "pz-your-work:links.title", // PROJECTZERO-PATCH(W30)
  },
  recents: {
    component: RecentActivityWidget,
    fullWidth: false,
    title: "pz-your-work:recent.title", // PROJECTZERO-PATCH(W30)
  },
  my_stickies: {
    component: null, // PROJECTZERO-PATCH(W30): the sidebar has them
    fullWidth: false,
    title: "stickies.title",
  },
  new_at_plane: {
    component: null,
    fullWidth: false,
    title: "home.new_at_plane.title",
  },
  quick_tutorial: {
    component: null,
    fullWidth: false,
    title: "home.quick_tutorial.title",
  },
  ...projectZeroHomeWidgets, // PROJECTZERO-PATCH(W30)
};

export const DashboardWidgets = observer(function DashboardWidgets() {
  // router
  const { workspaceSlug } = useParams();
  // store hooks
  const { toggleWidgetSettings, widgetsMap, showWidgetSettings, orderedWidgets, loading } = useHome();
  const { loader } = useProject();
  if (!workspaceSlug) return null;
  if (loading || loader !== "loaded") return <HomeLoader />;

  return (
    <>
      <ManageWidgetsModal
        workspaceSlug={workspaceSlug.toString()}
        isModalOpen={showWidgetSettings}
        handleOnClose={() => toggleWidgetSettings(false)}
      />
      {/* PROJECTZERO-PATCH(W19): Plane's quickstart guide is not shown */}

      {/* PROJECTZERO-PATCH(W30): they stand among the other parts of the overview of "Your work", so without any there is
      nothing to say */}
      {orderedWidgets.map((key) => {
        const WidgetComponent = HOME_WIDGETS_LIST[key]?.component;
        const isEnabled = widgetsMap[key]?.is_enabled;
        if (!WidgetComponent || !isEnabled) return null;
        return <WidgetComponent key={key} workspaceSlug={workspaceSlug.toString()} />;
      })}
    </>
  );
});
