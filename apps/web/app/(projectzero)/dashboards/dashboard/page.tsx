// SPDX-License-Identifier: AGPL-3.0-only

import { ProjectZeroDashboardPage } from "@/projectzero/dashboards/dashboard-page";
import type { Route } from "./+types/page";

export default function DashboardPage({ params }: Route.ComponentProps) {
  return <ProjectZeroDashboardPage key={params.dashboardId} {...params} />;
}
