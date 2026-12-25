// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { ContentWrapper } from "@/components/core/content-wrapper";
import { ProjectsAppPowerKProvider } from "@/components/power-k/projects-app-provider";
import { FlowPage } from "@/projectzero/automations/flow/page";
import type { Route } from "./+types/page";

/** The canvas has the whole window, without the sidebar, as the settings do. */
export default function AutomationPage({ params: { workspaceSlug, automationId } }: Route.ComponentProps) {
  return (
    <>
      <ProjectsAppPowerKProvider />
      <div className="relative flex size-full overflow-hidden rounded-lg border border-subtle">
        <main className="relative flex size-full flex-col overflow-hidden">
          <ContentWrapper className="w-full overflow-hidden bg-surface-1">
            <FlowPage key={automationId} workspaceSlug={workspaceSlug} id={automationId} />
          </ContentWrapper>
        </main>
      </div>
    </>
  );
}
