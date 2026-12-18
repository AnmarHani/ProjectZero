// SPDX-License-Identifier: AGPL-3.0-only

import { OrgdeskDashboardPage } from "@/orgdesk/dashboards/dashboard-page";
import type { Route } from "./+types/page";

export default function DashboardPage({ params }: Route.ComponentProps) {
  return <OrgdeskDashboardPage key={params.dashboardId} {...params} />;
}
