/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import {
  AnalyticsOutline,
  ArchiveOutline,
  CyclesOutline,
  DashboardsOutline, // ORGDESK-PATCH(WS4)
  DraftsOutline,
  HomeOutline,
  InboxOutline,
  MultipleStickyOutline,
  ProjectsOutline,
  WorkItemsOutline, // ORGDESK-PATCH(W5)
  TemplatesOutline, // ORGDESK-PATCH(WT1)
  YourWorkOutline,
} from "@makeplane/propel/icons";
import { cn } from "@plane/utils";

export const getSidebarNavigationItemIcon = (key: string, className: string = "") => {
  switch (key) {
    case "home":
      return <HomeOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "inbox":
      return <InboxOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "projects":
      return <ProjectsOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "views":
      // ORGDESK-PATCH(W5): "All work items", and not the views of a project
      return <WorkItemsOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "active_cycles":
      return <CyclesOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "analytics":
      return <AnalyticsOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "your_work":
      return <YourWorkOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "drafts":
      return <DraftsOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "archives":
      return <ArchiveOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "stickies":
      return <MultipleStickyOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "od_templates": // ORGDESK-PATCH(WT1)
      return <TemplatesOutline className={cn("size-4 flex-shrink-0", className)} />; // ORGDESK-PATCH(WT1)
    // ORGDESK-PATCH(WS4)
    case "dashboards":
      return <DashboardsOutline className={cn("size-4 flex-shrink-0", className)} />;
  }
};
