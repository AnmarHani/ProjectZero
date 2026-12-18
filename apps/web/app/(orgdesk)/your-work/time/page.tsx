// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { TimeWeekTab } from "@/orgdesk/time/week-tab";
import { OwnTab } from "@/orgdesk/your-work/own-tab";
import type { Route } from "./+types/page";

export default function TimePage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("od-time:tab")}>
      <TimeWeekTab workspaceSlug={params.workspaceSlug} />
    </OwnTab>
  );
}
