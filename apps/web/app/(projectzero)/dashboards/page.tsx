// SPDX-License-Identifier: AGPL-3.0-only

import { ProjectZeroDashboardsPage } from "@/projectzero/dashboards/page";
import type { Route } from "./+types/page";

export default function DashboardsPage({ params }: Route.ComponentProps) {
  return <ProjectZeroDashboardsPage workspaceSlug={params.workspaceSlug} />;
}
