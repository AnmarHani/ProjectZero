// SPDX-License-Identifier: AGPL-3.0-only

import { Banner } from "@makeplane/propel/components/banner";
import { useTranslation } from "@plane/i18n";

/**
 * Shown whenever a filter references a custom field the caller cannot see (restricted or deleted alike,
 * so the name and ID are never revealed).
 */
export function UnavailableNotice() {
  const { t } = useTranslation();
  return <Banner variant="warning" placement="inline" title={t("pz-filters:unavailable_notice")} />;
}
