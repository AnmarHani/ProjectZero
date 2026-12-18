// SPDX-License-Identifier: AGPL-3.0-only

import { OrgdeskDashboardsPage } from "@/orgdesk/dashboards/page";
import type { Route } from "./+types/page";

export default function DashboardsPage({ params }: Route.ComponentProps) {
  return <OrgdeskDashboardsPage workspaceSlug={params.workspaceSlug} />;
}
