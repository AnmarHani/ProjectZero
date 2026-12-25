// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";

/** Plane's not-found page inside the app: the same words for "does not exist" and "not yours". */
export function NotFound() {
  const { t } = useTranslation();
  return (
    <EmptyStateDetailed
      align="center"
      assetKey="error-404"
      assetClassName="size-40"
      title={t("pz-common:not_found.title")}
      description={t("pz-common:not_found.text")}
      customButton={
        <Button
          variant="primary"
          size="lg"
          stretch="auto"
          label={t("pz-common:not_found.home")}
          nativeButton={false}
          render={<Link href="/" />}
        />
      }
    />
  );
}
