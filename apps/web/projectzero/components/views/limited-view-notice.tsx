/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Banner } from "@makeplane/propel/components/banner";
import { useTranslation } from "@plane/i18n";

export function LimitedViewNotice({ canSave = false }: { canSave?: boolean }) {
  const { t } = useTranslation();
  return (
    <Banner
      variant="warning"
      placement="inline"
      title={t("pz-views:limited")}
      description={canSave ? t("pz-views:save_copy") : undefined}
    />
  );
}
