// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { MyTeamsTab } from "@/projectzero/team-work/my-teams-tab";
import { OwnTab } from "@/projectzero/your-work/own-tab";
import type { Route } from "./+types/page";

export default function MyTeamsPage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("pz-team-work:tab")}>
      <MyTeamsTab />
    </OwnTab>
  );
}
