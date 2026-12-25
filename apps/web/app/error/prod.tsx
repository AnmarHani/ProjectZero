/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// PROJECTZERO-PATCH(W19) begin
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
// layouts
import DefaultLayout from "@/layouts/default-layout";
import { ProjectZeroSupportContact } from "@/projectzero/support/support-contact";
// PROJECTZERO-PATCH(W19) end

// Production Error Component
interface ProdErrorComponentProps {
  onGoHome: () => void;
  onReload: () => void;
}

export function ProdErrorComponent({ onGoHome, onReload }: ProdErrorComponentProps) {
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
  return (
    <DefaultLayout>
      {/* The blocks illustration is themed through CSS tokens, so no theme lookup is needed here. */}
      <div className="size-full px-6">
        <EmptyStateDetailed
          align="center"
          assetKey="server-error"
          assetClassName="size-40"
          // PROJECTZERO-PATCH(W19) begin
          title={t("something_went_wrong")} // PROJECTZERO-PATCH(W20)
          description={t("pz-shell:error.text")}
          // PROJECTZERO-PATCH(W19) end
          customButton={
            <div className="flex flex-col items-center gap-4">
              {/* PROJECTZERO-PATCH(W19) */ <ProjectZeroSupportContact />}
              <div className="flex flex-col gap-4 sm:flex-row">
                {/* PROJECTZERO-PATCH(W20) */}
                <Button
                  variant="primary"
                  size="lg"
                  stretch="auto"
                  label={t("pz-shell:error.reload")}
                  onClick={onReload}
                />
                <Button
                  variant="secondary"
                  size="lg"
                  stretch="auto"
                  label={t("pz-common:not_found.home")} // PROJECTZERO-PATCH(W19)
                  onClick={onGoHome}
                />
              </div>
            </div>
          }
        />
      </div>
    </DefaultLayout>
  );
}
