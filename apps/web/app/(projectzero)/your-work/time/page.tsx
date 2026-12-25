// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { TimeWeekTab } from "@/projectzero/time/week-tab";
import { OwnTab } from "@/projectzero/your-work/own-tab";
import type { Route } from "./+types/page";

export default function TimePage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("pz-time:tab")}>
      <TimeWeekTab workspaceSlug={params.workspaceSlug} />
    </OwnTab>
  );
}
