// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";

type Props = { hasMore: boolean; isLoadingMore: boolean; loadMore: () => unknown };

/** The end of a list that has another page. */
export function LoadMore({ hasMore, isLoadingMore, loadMore }: Props) {
  const { t } = useTranslation();
  if (!hasMore) return null;
  return (
    <Row className="py-3">
      <Button
        size="sm"
        variant="ghost"
        stretch="auto"
        label={t("common.load_more")}
        loading={isLoadingMore}
        onClick={() => void loadMore()}
      />
    </Row>
  );
}
