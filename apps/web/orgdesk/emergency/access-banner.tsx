// SPDX-License-Identifier: AGPL-3.0-only

import { Banner } from "@makeplane/propel/components/banner";
import { useTranslation } from "@plane/i18n";
import { dateAndTime } from "@/orgdesk/i18n/dates";

/** Stays above the opened item for as long as it can be read. */
export function AccessBanner({ reason, expires_at }: { reason: string; expires_at: string }) {
  const { t } = useTranslation();
  return (
    <Banner
      variant="danger"
      placement="page"
      title={t("od-emergency:banner.until", { time: dateAndTime(expires_at) })}
      description={t("od-emergency:banner.reason", { reason })}
    />
  );
}
