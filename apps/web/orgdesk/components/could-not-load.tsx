// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";

/** In the place of what could not be loaded, with a button to try it again. */
export function CouldNotLoad({ title, retry }: { title: string; retry: () => unknown }) {
  const { t } = useTranslation();
  return (
    <EmptyStateDetailed
      align="center"
      title={title}
      customButton={
        <Button size="lg" variant="secondary" stretch="auto" label={t("common.retry")} onClick={() => void retry()} />
      }
    />
  );
}
