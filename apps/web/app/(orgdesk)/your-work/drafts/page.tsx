// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { DraftsTab } from "@/orgdesk/your-work/drafts-tab";
import { OwnTab } from "@/orgdesk/your-work/own-tab";
import type { Route } from "./+types/page";

export default function DraftsPage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("od-your-work:tab.drafts")}>
      <DraftsTab workspaceSlug={params.workspaceSlug} />
    </OwnTab>
  );
}
