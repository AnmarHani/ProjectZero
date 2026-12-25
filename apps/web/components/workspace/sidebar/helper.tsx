/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import {
  AnalyticsOutline,
  ArchiveOutline,
  AutomationsOutline, // PROJECTZERO-PATCH(W44)
  CalendarOutline, // PROJECTZERO-PATCH(WM492)
  ClipboardOutline, // PROJECTZERO-PATCH(W78)
  CustomersOutline, // PROJECTZERO-PATCH(W86)
  CyclesOutline,
  DashboardsOutline, // PROJECTZERO-PATCH(WS4)
  DocumentationOutline, // PROJECTZERO-PATCH(WD482)
  DraftsOutline,
  HomeOutline,
  InboxOutline,
  MultipleStickyOutline,
  ProjectsOutline,
  WorkItemsOutline, // PROJECTZERO-PATCH(W5)
  TemplatesOutline, // PROJECTZERO-PATCH(WT1)
  ViewsOutline, // PROJECTZERO-PATCH(W41)
  YourWorkOutline,
} from "@makeplane/propel/icons";
import { cn } from "@plane/utils";

export const getSidebarNavigationItemIcon = (key: string, className: string = "") => {
  switch (key) {
    case "home":
      return <HomeOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "meetings": // PROJECTZERO-PATCH(WM492)
      return <CalendarOutline className={cn("size-4 flex-shrink-0", className)} />; // PROJECTZERO-PATCH(WM492)
    case "inbox":
      return <InboxOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "projects":
      return <ProjectsOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "saved_views": // PROJECTZERO-PATCH(W41)
      return <ViewsOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "views":
      // PROJECTZERO-PATCH(W5): "All work items", and not the views of a project
      return <WorkItemsOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "active_cycles":
      return <CyclesOutline className={cn("size-4 flex-shrink-0", className)} />;
    case "automations": // PROJECTZERO-PATCH(W44)
      return <AutomationsOutline className={cn("size-4 flex-shrink-0", className)} />;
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
    case "pz_clients": // PROJECTZERO-PATCH(W86)
      return <CustomersOutline className={cn("size-4 flex-shrink-0", className)} />; // PROJECTZERO-PATCH(W86)
    case "pz_templates": // PROJECTZERO-PATCH(WT1)
      return <TemplatesOutline className={cn("size-4 flex-shrink-0", className)} />; // PROJECTZERO-PATCH(WT1)
    case "docs": // PROJECTZERO-PATCH(WD482)
      return <DocumentationOutline className={cn("size-4 flex-shrink-0", className)} />; // PROJECTZERO-PATCH(WD482)
    case "forms": // PROJECTZERO-PATCH(W78)
      return <ClipboardOutline className={cn("size-4 flex-shrink-0", className)} />; // PROJECTZERO-PATCH(W78)
    // PROJECTZERO-PATCH(WS4)
    case "dashboards":
      return <DashboardsOutline className={cn("size-4 flex-shrink-0", className)} />;
  }
};
