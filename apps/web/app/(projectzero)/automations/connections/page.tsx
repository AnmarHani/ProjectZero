// SPDX-License-Identifier: AGPL-3.0-only

import { ConnectionsPage } from "@/projectzero/automations/connections/page";
import type { Route } from "./+types/page";

export default function AutomationConnectionsPage({ params }: Route.ComponentProps) {
  return <ConnectionsPage workspaceSlug={params.workspaceSlug} />;
}
