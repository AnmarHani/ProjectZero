// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { ApprovalsTab } from "@/orgdesk/components/requests/approvals/approvals-tab";
import { OwnTab } from "@/orgdesk/your-work/own-tab";
import type { Route } from "./+types/page";

export default function ApprovalsPage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("od-requests:tab.approvals")}>
      <ApprovalsTab />
    </OwnTab>
  );
}
