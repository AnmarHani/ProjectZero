// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { RequestsTab } from "@/orgdesk/components/requests/list/requests-tab";
import { OwnTab } from "@/orgdesk/your-work/own-tab";
import type { Route } from "./+types/page";

export default function RequestsPage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("od-requests:tab.requests")}>
      <RequestsTab />
    </OwnTab>
  );
}
