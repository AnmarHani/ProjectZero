/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import Link from "next/link";
// ui
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n"; // ORGDESK-PATCH(W20)
import { PageHead } from "@/components/core/page-title"; // ORGDESK-PATCH(W20)
// types
import type { Route } from "./+types/not-found";

export const meta: Route.MetaFunction = () => [
  { title: "404 - Page Not Found" }, // od-text-ok: `PageHead` puts the translated one in its place
  { name: "robots", content: "noindex, nofollow" },
];

function PageNotFound({ params }: Partial<Route.ComponentProps>) {
  // ORGDESK-PATCH(W20): the workspace wrapper shows this page too, for a moment also while it loads. Its tab keeps its name
  const isOwnRoute = params?.["*"] !== undefined;
  const { t } = useTranslation(); // ORGDESK-PATCH(W20)
  return (
    <div className="h-screen w-full overflow-hidden bg-surface-1 p-4">
      {isOwnRoute && <PageHead title={t("od-shell:error.not_found_tab")} />} {/* ORGDESK-PATCH(W20) */}
      <EmptyStateDetailed
        align="center"
        assetKey="error-404"
        assetClassName="size-40"
        // ORGDESK-PATCH(W19): the same words for "does not exist" and "not yours"
        title={t("od-common:not_found.title")} // ORGDESK-PATCH(W20)
        description={t("od-common:not_found.text")} // ORGDESK-PATCH(W20)
        customButton={
          <Button
            variant="primary"
            size="lg"
            stretch="auto"
            label={t("od-common:not_found.home")} // ORGDESK-PATCH(W20)
            nativeButton={false}
            render={<Link href="/" />}
          />
        }
      />
    </div>
  );
}

export default PageNotFound;
