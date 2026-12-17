/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// ORGDESK-PATCH(W19) begin
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
// layouts
import DefaultLayout from "@/layouts/default-layout";
import { OrgdeskSupportContact } from "@/orgdesk/support/support-contact";
// ORGDESK-PATCH(W19) end

// Production Error Component
interface ProdErrorComponentProps {
  onGoHome: () => void;
  onReload: () => void;
}

export function ProdErrorComponent({ onGoHome, onReload }: ProdErrorComponentProps) {
  return (
    <DefaultLayout>
      {/* The blocks illustration is themed through CSS tokens, so no theme lookup is needed here. */}
      <div className="size-full px-6">
        <EmptyStateDetailed
          align="center"
          assetKey="server-error"
          assetClassName="size-40"
          // ORGDESK-PATCH(W19) begin
          title="Something went wrong"
          description="Reload the page. If it happens again, tell your support contact what you were doing."
          // ORGDESK-PATCH(W19) end
          customButton={
            <div className="flex flex-col items-center gap-4">
              {/* ORGDESK-PATCH(W19) */ <OrgdeskSupportContact />}
              <div className="flex flex-col gap-4 sm:flex-row">
                <Button variant="primary" size="lg" stretch="auto" label="Reload" onClick={onReload} />
                <Button variant="secondary" size="lg" stretch="auto" label="Go to home" onClick={onGoHome} />
              </div>
            </div>
          }
        />
      </div>
    </DefaultLayout>
  );
}
